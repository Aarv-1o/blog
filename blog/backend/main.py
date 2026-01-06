from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from graph import graph
import uvicorn
import sqlite3
import time
from collections import defaultdict


def init_blog_db():
    conn = sqlite3.connect("inko_blogs.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS blogs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            user_name TEXT,
            topic TEXT,
            tone TEXT,
            length TEXT,
            content TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

init_blog_db()


app = FastAPI(title="Inko Blog Manager API")

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiting storage
# {session_id: [timestamps]}
request_history = defaultdict(list)
session_counts = defaultdict(int)

RATE_LIMIT_SECONDS = 60
MAX_REQUESTS_PER_MINUTE = 5
MAX_MESSAGES_PER_SESSION = 20

def is_rate_limited(session_id: str) -> bool:
    now = time.time()
    # Remove timestamps older than RATE_LIMIT_SECONDS
    request_history[session_id] = [t for t in request_history[session_id] if now - t < RATE_LIMIT_SECONDS]
    
    if len(request_history[session_id]) >= MAX_REQUESTS_PER_MINUTE:
        return True
    
    request_history[session_id].append(now)
    return False

class ChatRequest(BaseModel):
    message: str
    session_id: str

class SaveBlogRequest(BaseModel):
    session_id: str
    user_name: str
    topic: str
    tone: str
    length: str
    content: str

class ChatResponse(BaseModel):
    reply: str
    session_id: str

@app.get("/")
async def root():
    return {"message": "Inko Blog Manager API is running!"}

@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    # 1. Check Rate Limit
    if is_rate_limited(request.session_id):
        raise HTTPException(status_code=429, detail="Too many requests. Please wait a minute.")

    # 2. Check Session Message Limit
    if session_counts[request.session_id] >= MAX_MESSAGES_PER_SESSION:
        raise HTTPException(status_code=403, detail="Session message limit reached. Please start a new session.")

    try:
        config = {"configurable": {"thread_id": request.session_id}}
        
        result = await graph.ainvoke(
            {"messages": [{"role": "user", "content": request.message}]},
            config=config
        )
        
        reply = result["messages"][-1].content
        
        # Increment session message count on success
        session_counts[request.session_id] += 1
        
        return ChatResponse(reply=reply, session_id=request.session_id)
    
    except Exception as e:
        print(f"Error in chat_endpoint: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/save-blog")
async def save_blog(data: SaveBlogRequest):
    try:
        conn = sqlite3.connect("inko_blogs.db")
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO blogs (session_id, user_name, topic, tone, length, content)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            data.session_id,
            data.user_name,
            data.topic,
            data.tone,
            data.length,
            data.content
        ))

        conn.commit()
        blog_id = cursor.lastrowid
        conn.close()

        return {"status": "saved", "id": blog_id}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/blogs/{session_id}")
async def get_user_blogs(session_id: str):
    """Get all blogs for a user session (list view)"""
    try:
        conn = sqlite3.connect("inko_blogs.db")
        cursor = conn.cursor()

        # First check if table has data
        cursor.execute("SELECT COUNT(*) FROM blogs WHERE session_id = ?", (session_id,))
        count = cursor.fetchone()[0]
        print(f"Found {count} blogs for session {session_id}")

        cursor.execute("""
            SELECT id, topic, tone, length, content, created_at
            FROM blogs
            WHERE session_id = ?
            ORDER BY created_at DESC
        """, (session_id,))

        rows = cursor.fetchall()
        conn.close()

        blogs = []
        for row in rows:
            blogs.append({
                "id": row[0],
                "topic": row[1] or "Untitled",
                "tone": row[2] or "Not specified",
                "length": row[3] or "Not specified",
                "content": row[4] or "No content",
                "created_at": row[5]
            })

        print(f"Returning {len(blogs)} blogs")
        return blogs

    except Exception as e:
        print(f"Error in get_user_blogs: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/blog/{blog_id}")
async def get_single_blog(blog_id: int):
    """Get a single blog by ID (for full view)"""
    try:
        conn = sqlite3.connect("inko_blogs.db")
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, session_id, user_name, topic, tone, length, content, created_at
            FROM blogs
            WHERE id = ?
        """, (blog_id,))

        row = cursor.fetchone()
        conn.close()

        if not row:
            raise HTTPException(status_code=404, detail="Blog not found")

        blog = {
            "id": row[0],
            "session_id": row[1],
            "user_name": row[2],
            "topic": row[3],
            "tone": row[4],
            "length": row[5],
            "content": row[6],
            "created_at": row[7]
        }

        return blog

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/blog/{blog_id}")
async def delete_blog(blog_id: int):
    """Delete a blog by ID"""
    try:
        conn = sqlite3.connect("inko_blogs.db")
        cursor = conn.cursor()

        cursor.execute("DELETE FROM blogs WHERE id = ?", (blog_id,))
        
        if cursor.rowcount == 0:
            conn.close()
            raise HTTPException(status_code=404, detail="Blog not found")
        
        conn.commit()
        conn.close()

        return {"status": "deleted", "id": blog_id}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/debug/all-blogs")
async def get_all_blogs_debug():
    """Debug endpoint to see ALL blogs in database"""
    try:
        conn = sqlite3.connect("inko_blogs.db")
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, session_id, user_name, topic, tone, length, 
                   substr(content, 1, 100) as content_preview, created_at
            FROM blogs
            ORDER BY created_at DESC
        """)

        rows = cursor.fetchall()
        conn.close()

        blogs = []
        for row in rows:
            blogs.append({
                "id": row[0],
                "session_id": row[1],
                "user_name": row[2],
                "topic": row[3],
                "tone": row[4],
                "length": row[5],
                "content_preview": row[6],
                "created_at": row[7]
            })

        return {
            "total_blogs": len(blogs),
            "blogs": blogs
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8003)