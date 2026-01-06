const API_URL = 'http://localhost:8003/chat';

let SESSION_ID = localStorage.getItem("inko_session");
if (!SESSION_ID) {
  SESSION_ID = 'user_' + Math.random().toString(36).substr(2, 9);
  localStorage.setItem("inko_session", SESSION_ID);
}

const chatMessages = document.getElementById('chatMessages');
const chatInput = document.getElementById('chatInput');
const sendBtn = document.getElementById('sendBtn');
const loading = document.getElementById('loading');

function addMessage(content, isUser) {
  const messageDiv = document.createElement('div');
  messageDiv.className = `message ${isUser ? 'user-message' : 'bot-message'}`;
  messageDiv.textContent = content;
  chatMessages.appendChild(messageDiv);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function setLoading(isLoading) {
  loading.style.display = isLoading ? 'block' : 'none';
  sendBtn.disabled = isLoading;
  chatInput.disabled = isLoading;
}

let isProcessing = false;

async function sendMessage() {
  if (isProcessing) return;
  const message = chatInput.value.trim();
  if (!message) return;

  isProcessing = true;
  addMessage(message, true);
  chatInput.value = '';
  setLoading(true);

  try {
    const response = await fetch(API_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: message,
        session_id: SESSION_ID
      })
    });

    // Check response status
    if (!response.ok) {
      if (response.status === 429) {
        addMessage('⚠️ Too many requests. Please wait a moment before sending another message.', false);
        return;
      }
      if (response.status === 403) {
        addMessage('🚫 Session limit reached. Please refresh the page to start a new chat.', false);
        return;
      }
      throw new Error(`Server returned ${response.status}`);
    }

    const data = await response.json();
    addMessage(data.reply, false);

  } catch (error) {
    console.error('Chat error:', error);
    if (!error.message.includes('Server returned')) {
      addMessage('❌ Connection error. Please check your internet.', false);
    } else {
      addMessage('❌ Something went wrong. Please try again.', false);
    }
  } finally {
    isProcessing = false;
    setLoading(false);
    chatInput.focus();
  }
}

sendBtn.addEventListener('click', sendMessage);

chatInput.addEventListener('keypress', (e) => {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
});