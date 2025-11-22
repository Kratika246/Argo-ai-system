"""Flask API application"""
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
import sys
sys.path.append('..')
from src.chatbot.chatbot_core import SimpleChatbot
from config.settings import config

app = Flask(__name__)
CORS(app)

# Initialize chatbot
try:
    chatbot = SimpleChatbot('data/processed/argo_chatbot_intents.json')
except:
    chatbot = None
    print("Warning: Chatbot intents not found")

@app.route('/')
def home():
    return render_template('chat.html')

@app.route('/chat', methods=['POST'])
def chat():
    data = request.json
    message = data.get('message', '')
    session_id = data.get('session_id', 'web_session')
    
    if not chatbot:
        return jsonify({'response': 'Chatbot not initialized', 'error': True})
    
    result = chatbot.get_response(message, session_id)
    return jsonify(result)

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok'})

if __name__ == '__main__':
    print(f"Starting server on {config.API_HOST}:{config.API_PORT}")
    app.run(host=config.API_HOST, port=config.API_PORT, debug=config.DEBUG)
