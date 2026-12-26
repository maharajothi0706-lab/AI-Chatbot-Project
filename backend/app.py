
from pathlib import Path
from flask import Flask, request, jsonify, send_from_directory, session
import requests
import os

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app = Flask(__name__)

# Session configuration
app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY",
    "change-this-to-a-random-secret-before-deployment"
)

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "llama3.2"


@app.route("/")
def home():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/<path:filename>")
def frontend_files(filename):
    return send_from_directory(FRONTEND_DIR, filename)


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    user_message = data.get("message", "").strip()

    if not user_message:
        return jsonify({"error": "Message cannot be empty"}), 400

    # Initialize conversation history
    if "messages" not in session:
        session["messages"] = []

    # Add user message
    messages = session["messages"]
    messages.append({
        "role": "user",
        "content": user_message
    })

    # Keep the latest 20 messages
    messages = messages[-20:]

    # Add assistant instructions
    conversation = [
        {
            "role": "system",
            "content": (
                "You are a helpful AI assistant. "
                "Give clear, structured answers using headings, "
                "bullet points and examples when useful. "
                "Remember the conversation context."
            )
        }
    ] + messages

    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": MODEL_NAME,
                "messages": conversation,
                "stream": False
            },
            timeout=180
        )

        response.raise_for_status()

        result = response.json()
        bot_reply = result["message"]["content"]

        # Save conversation
        messages.append({
            "role": "assistant",
            "content": bot_reply
        })

        session["messages"] = messages
        session.modified = True

        return jsonify({"reply": bot_reply})

    except requests.exceptions.RequestException as error:
        print("Ollama error:", error)
        # Remove the failed user message
        session["messages"] = session["messages"][:-1]

        return jsonify({
            "error": "Unable to connect to the local AI model."
        }), 500


@app.route("/clear", methods=["POST"])
def clear_chat():
    session.pop("messages", None)
    return jsonify({"message": "Chat history cleared successfully"})


if __name__ == "__main__":
    app.run(debug=True)
