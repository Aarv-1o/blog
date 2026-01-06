import os
from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv

load_dotenv()

llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash",
    google_api_key=os.getenv("GOOGLE_API_KEY")
)

try:
    response = llm.invoke("Hello, how are you?")
    print(f"Response: {response.content}")
except Exception as e:
    print(f"Error: {e}")
