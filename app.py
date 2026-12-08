import os
import re
import uuid
import sqlite3
import logging
import operator
from datetime import datetime

from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv
from google import genai
from google.genai import types
from werkzeug.utils import secure_filename

load_dotenv()

# ---------------- CONFIGURATION ----------------

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "amazon-assist-secret")

app.config["UPLOAD_FOLDER"] = "uploads"
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

DB_PATH = "chatbot.db"

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}

logging.basicConfig(level=logging.INFO)

API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")

GEMINI_MODEL = "gemini-3.1-flash-litepython "

client = None

if API_KEY:
    client = genai.Client(
        api_key=API_KEY,
        http_options=types.HttpOptions(timeout=120000)
    )


# ---------------- DATABASE ----------------

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY,
            title TEXT,
            created_at TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            sender TEXT,
            message TEXT,
            created_at TEXT
        )
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_messages_session
        ON messages(session_id)
    """)

    conn.commit()
    conn.close()


def save_message(session_id, sender, message):
    conn = get_db()

    conn.execute("""
        INSERT INTO messages
        (session_id, sender, message, created_at)
        VALUES (?, ?, ?, ?)
    """, (
        session_id,
        sender,
        message,
        datetime.now().isoformat()
    ))

    conn.commit()
    conn.close()


# ---------------- INSTANT GREETINGS ----------------

def greeting_reply(message):
    text = message.lower().strip().rstrip("!.,?")

    greetings = {
        "hi": "Hello! Welcome to Amazon Assist. How can I help you?",
        "hello": "Hello! Welcome to Amazon Assist. What can I help you with?",
        "hey": "Hey! Welcome to Amazon Assist. How can I assist you?",
        "good morning": "Good morning! Welcome to Amazon Assist.",
        "good afternoon": "Good afternoon! How can I help you?",
        "good evening": "Good evening! Welcome to Amazon Assist."
    }

    return greetings.get(text)


# ---------------- INSTANT CUSTOMER SUPPORT ----------------

def answer_customer(message):
    text = message.lower().strip()

    # Track order
    if any(word in text for word in [
        "track order", "track my order", "where is my order",
        "order status", "delivery status", "my order"
    ]):
        return (
            "You can track your Amazon order using these steps:\n\n"
            "1. Open the Amazon app or website.\n"
            "2. Go to Your Orders.\n"
            "3. Select the order you want to track.\n"
            "4. Click Track Package.\n\n"
            "You can see the latest delivery updates there. "
            "I cannot access your actual order details from this chatbot."
        )

    # Return item
    if any(word in text for word in [
        "return item", "return product", "return my product",
        "how to return", "return an item", "return my order"
    ]):
        return (
            "To return an Amazon product:\n\n"
            "1. Open the Amazon app.\n"
            "2. Go to Your Orders.\n"
            "3. Select the product.\n"
            "4. Choose Return or Replace Items, if available.\n"
            "5. Select a reason and follow the instructions.\n\n"
            "Return options depend on the product's return eligibility."
        )

    # Refund status
    if any(word in text for word in [
        "refund status", "where is my refund", "check my refund",
        "refund not received", "refund pending", "refund"
    ]):
        return (
            "To check your Amazon refund status:\n\n"
            "1. Open the Amazon app.\n"
            "2. Go to Your Orders.\n"
            "3. Select the returned or cancelled order.\n"
            "4. Check the refund information.\n\n"
            "The refund time depends on your payment method. "
            "For account-specific updates, check your Amazon account."
        )

    # Payment issues
    if any(word in text for word in [
        "payment issue", "payment problem", "payment failed",
        "payment declined", "money deducted", "charged twice",
        "double payment", "payment"
    ]):
        return (
            "I can help with Amazon payment issues.\n\n"
            "1. Check your bank or payment app for the transaction status.\n"
            "2. Open Amazon and go to Your Orders.\n"
            "3. Check whether the order was successfully placed.\n"
            "4. Check your payment methods and transaction details.\n"
            "5. If money was deducted but the order failed, contact "
            "Amazon Customer Service through the app.\n\n"
            "Never share your password, OTP or full card details."
        )

    return None


# ---------------- SIMPLE CALCULATOR ----------------

def answer_arithmetic(message):
    text = message.lower().strip()

    text = re.sub(r"^(what is|calculate|solve)\s+", "", text)
    text = text.replace("×", "*").replace("÷", "/")

    match = re.fullmatch(
        r"\s*(-?\d+(?:\.\d+)?)\s*([+\-*/])\s*(-?\d+(?:\.\d+)?)\s*\??\s*",
        text
    )

    if not match:
        return None

    a = float(match.group(1))
    op = match.group(2)
    b = float(match.group(3))

    operations = {
        "+": operator.add,
        "-": operator.sub,
        "*": operator.mul,
        "/": operator.truediv
    }

    if op == "/" and b == 0:
        return "Division by zero is not possible."

    result = operations[op](a, b)

    if result.is_integer():
        result = int(result)

    return f"The answer is {result}."


# ---------------- GEMINI API ----------------

def generate_gemini_reply(message):
    if not client:
        return "Gemini API is not configured. Please check your API key in the .env file."

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=message,
            config={
                "max_output_tokens": 300,
                "temperature": 0.5
            }
        )

        if response and response.text:
            return response.text.strip()

        return "I couldn't generate an answer. Please try asking in a different way."

    except Exception as e:
        print("Gemini API Error:", repr(e), flush=True)

        error_message = str(e).lower()

        if "429" in error_message or "resource_exhausted" in error_message:
            return "Gemini's free API quota has been reached. Please try again after the quota resets."

        if "timeout" in error_message:
            return "Gemini is taking too long to respond. Please try again."

        return "Gemini is temporarily unavailable. Please try again later."

    if not client:
        return "Gemini API key not found. Please check your .env file."

    prompt = f"""
You are Amazon Assist, a helpful AI customer support chatbot.

Answer Amazon-related questions about orders, delivery, returns,
refunds, payments, cancellations and products.

Also answer general knowledge, technology, education,
programming and other questions.

Instructions:
- Understand the user's question.
- Give a direct and useful answer.
- Use simple, friendly language.
- Keep answers clear and reasonably concise.
- Never invent live order status or claim to access an
  Amazon customer's account.
- Explain when the user needs to check their Amazon account.

User question: {message}
"""

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.4,
                max_output_tokens=400
            )
        )

        if response.text:
            return response.text.strip()

        return "I couldn't generate an answer. Please try again."

    except Exception as error:
        print("GEMINI API ERROR:", repr(error), flush=True)

        error_text = str(error)

        if "429" in error_text or "RESOURCE_EXHAUSTED" in error_text:
            return (
                "Gemini API daily quota has been reached. "
                "Please try again after the quota resets."
            )

        return (
            "Gemini is temporarily unavailable. "
            "Please try again later."
        )


# ---------------- FILE UPLOAD ----------------

def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


# ---------------- HOME PAGE ----------------

@app.route("/")
def home():
    return render_template("index.html")


# ---------------- SESSIONS ----------------

@app.route("/api/sessions", methods=["GET", "POST"])
def sessions():

    conn = get_db()

    if request.method == "POST":
        session_id = str(uuid.uuid4())

        conn.execute("""
            INSERT INTO sessions (id, title, created_at)
            VALUES (?, ?, ?)
        """, (
            session_id,
            "New Conversation",
            datetime.now().isoformat()
        ))

        conn.commit()
        conn.close()

        return jsonify({"id": session_id})

    rows = conn.execute("""
        SELECT id, title FROM sessions
        ORDER BY created_at DESC
    """).fetchall()

    conn.close()

    return jsonify([dict(row) for row in rows])


# ---------------- CHAT HISTORY ----------------

@app.route("/api/history/<session_id>")
def history(session_id):

    conn = get_db()

    rows = conn.execute("""
        SELECT sender, message, created_at
        FROM messages
        WHERE session_id = ?
        ORDER BY id ASC
    """, (session_id,)).fetchall()

    conn.close()

    return jsonify([dict(row) for row in rows])


# ---------------- CHAT API ----------------

@app.route("/api/chat", methods=["POST"])
def chat():

    message = request.form.get("message", "").strip()
    session_id = request.form.get("session_id", "").strip()
    photo = request.files.get("photo")

    if not session_id:
        session_id = str(uuid.uuid4())

        conn = get_db()

        conn.execute("""
            INSERT INTO sessions (id, title, created_at)
            VALUES (?, ?, ?)
        """, (
            session_id,
            "New Conversation",
            datetime.now().isoformat()
        ))

        conn.commit()
        conn.close()

    if not message and not photo:
        return jsonify({"error": "Please enter a message."}), 400

    if photo and photo.filename:
        if allowed_file(photo.filename):
            filename = secure_filename(photo.filename)
            unique_name = str(uuid.uuid4()) + "_" + filename

            photo.save(
                os.path.join(app.config["UPLOAD_FOLDER"], unique_name)
            )

        if not message:
            message = "I uploaded a product photo. Please help me with it."

    save_message(session_id, "user", message)

    # First: instant greeting
    reply = greeting_reply(message)

    # Second: instant Amazon support
    if reply is None:
        reply = answer_customer(message)

    # Third: calculator
    if reply is None:
        reply = answer_arithmetic(message)

    # Fourth: Gemini API for other questions
    if reply is None:
        reply = generate_gemini_reply(message)

    save_message(session_id, "bot", reply)

    conn = get_db()

    conn.execute("""
        UPDATE sessions
        SET title = ?
        WHERE id = ? AND title = 'New Conversation'
    """, (
        (message[:35] if message else "Product photo"),
        session_id
    ))

    conn.commit()
    conn.close()

    return jsonify({
        "reply": reply,
        "session_id": session_id
    })


# ---------------- ERROR HANDLING ----------------

@app.errorhandler(413)
def file_too_large(error):
    return jsonify({
        "error": "Image is too large. Please upload an image under 5 MB."
    }), 413


# ---------------- START APPLICATION ----------------

initialize_database()

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True,
        threaded=True
    )