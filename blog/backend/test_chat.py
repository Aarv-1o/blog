import requests
import json

url = "http://localhost:8003/chat"
data = {
    "message": "Hello, I am Joy",
    "session_id": "test_session_123"
}

try:
    response = requests.post(url, json=data)
    print(f"Status Code: {response.status_code}")
    print(f"Response Body: {response.json()}")
except Exception as e:
    print(f"Error: {e}")
