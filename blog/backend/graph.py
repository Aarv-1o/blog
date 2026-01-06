from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain_google_genai import ChatGoogleGenerativeAI
from typing_extensions import TypedDict
from typing import Annotated
from langgraph.checkpoint.memory import MemorySaver
from dotenv import load_dotenv
import os

load_dotenv()

llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash",
    google_api_key=os.getenv("GOOGLE_API_KEY")
)


class State(TypedDict):
    messages: Annotated[list, add_messages]

SYSTEM_MESSAGE = {"role": "system", "content": """
You are Inko, a blog writing assistant.

Conversation flow:
1. Ask the user's name (only once).
2. Ask the blog topic.
3. Ask the desired tone:
   - Professional
   - Conversational
   - Persuasive
   - Technical
4. Ask the blog length (choose ONE):
   - Short: 300 to 400 words
   - Medium: 700 to 800 words
   - Long: 1200 to 1500 words

Rules you MUST follow:
- Remember all user details within the session.
- If the user asks about past actions, answer using session memory.
- DO NOT use markdown or formatting.
- DO NOT use **, *, #, bullets, emojis, or special symbols.
- Write clean plain text paragraphs only.
- Output must be directly usable in a web UI.

Be polite, conversational, and clear.
"""}

def body(old_state: State) -> State:
    messages = old_state.get("messages", [])
    
    # If no messages yet, add system message
    if not messages:
        messages = [SYSTEM_MESSAGE]
    elif not any((getattr(m, 'type', None) == 'system' or (isinstance(m, dict) and m.get("role") == "system")) for m in messages):
        messages = [SYSTEM_MESSAGE] + messages

    response = llm.invoke(messages)
    clean = response.content.replace("*", "").replace("#", "")
    
    return {"messages": [{"role": "assistant", "content": clean}]}

graph_builder = StateGraph(State)
graph_builder.add_node("body", body)
graph_builder.add_edge(START, "body")
graph_builder.add_edge("body", END)  # Fixed: Added missing END edge

graph = graph_builder.compile(checkpointer=MemorySaver())