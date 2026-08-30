#   app.py — AI-Powered Quiz Generator
#
#   Flow:
#     1. User uploads a document (PDF/DOCX/TXT) on the home page.
#     2. document_loader.py extracts + chunks the text.
#     3. vector_store.py embeds the chunks (Ollama embeddings) and
#        stores them in Chroma, then retrieves the most relevant ones.
#     4. quiz_generator.py asks a local Ollama LLM to write MCQs from
#        those chunks and returns clean JSON.
#     5. The quiz is stored in-memory (QUIZZES dict) and shown to the
#        user, who answers and gets scored.
#
#   Nothing here calls an external paid API — Ollama runs locally, and
#   Chroma stores vectors on your own disk.

import os
import uuid
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

from utils.document_loader import load_and_chunk
from utils.vector_store import build_vector_store, get_relevant_chunks, delete_collection
from utils.quiz_generator import generate_mcqs

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-key")

UPLOAD_DIR = "uploads"
ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}
os.makedirs(UPLOAD_DIR, exist_ok=True)

# In-memory store of generated quizzes: {quiz_id: {"questions": [...], "collection": "..."}}
# Simple and fine for a single-user / demo app. Swap for a real DB for production.
QUIZZES = {}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


# ── Home page: upload form ────────────────────────────────────────────────────
@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


# ── Handle upload, run the pipeline, create the quiz ──────────────────────────
@app.route("/generate", methods=["POST"])
def generate():
    uploaded_file = request.files.get("document")
    num_questions = int(request.form.get("num_questions", 5))
    difficulty = request.form.get("difficulty", "medium")

    if not uploaded_file or uploaded_file.filename == "":
        flash("Please choose a file to upload.")
        return redirect(url_for("index"))

    if not allowed_file(uploaded_file.filename):
        flash("Unsupported file type. Please upload a PDF, DOCX, or TXT file.")
        return redirect(url_for("index"))

    # Save the file to disk (needed for pypdf/python-docx to read it)
    filename = secure_filename(uploaded_file.filename)
    save_path = os.path.join(UPLOAD_DIR, uuid.uuid4().hex[:8] + "_" + filename)
    uploaded_file.save(save_path)

    try:
        # 1. Extract + chunk the document text
        chunks = load_and_chunk(save_path)

        # 2. Embed chunks into a fresh Chroma collection
        vector_store, collection_name = build_vector_store(chunks)

        # 3. Retrieve a broad, representative set of chunks to base questions on
        k = min(max(num_questions * 2, 6), len(chunks))
        relevant_chunks = get_relevant_chunks(vector_store, k=k)

        # 4. Ask the local LLM to generate the MCQs
        questions = generate_mcqs(relevant_chunks, num_questions=num_questions, difficulty=difficulty)

        # 5. Store the quiz in memory and hand the user a quiz_id
        quiz_id = uuid.uuid4().hex[:10]
        QUIZZES[quiz_id] = {
            "questions": questions,
            "collection": collection_name,
            "source_file": filename,
        }

        return redirect(url_for("take_quiz", quiz_id=quiz_id))

    except Exception as e:
        flash("Something went wrong generating the quiz: " + str(e))
        return redirect(url_for("index"))

    finally:
        # Clean up the uploaded file from disk — we only needed it briefly
        if os.path.exists(save_path):
            os.remove(save_path)


# ── Show the quiz for the user to take ────────────────────────────────────────
@app.route("/quiz/<quiz_id>", methods=["GET"])
def take_quiz(quiz_id):
    quiz = QUIZZES.get(quiz_id)
    if not quiz:
        flash("That quiz doesn't exist or has expired. Please generate a new one.")
        return redirect(url_for("index"))

    return render_template(
        "quiz.html",
        quiz_id=quiz_id,
        questions=quiz["questions"],
        source_file=quiz["source_file"],
    )


# ── Grade the submitted answers ───────────────────────────────────────────────
@app.route("/submit/<quiz_id>", methods=["POST"])
def submit_quiz(quiz_id):
    quiz = QUIZZES.get(quiz_id)
    if not quiz:
        flash("That quiz doesn't exist or has expired. Please generate a new one.")
        return redirect(url_for("index"))

    questions = quiz["questions"]
    score = 0
    results = []

    for i, q in enumerate(questions):
        user_answer = request.form.get("q" + str(i))
        is_correct = (user_answer == q["correct_answer"])
        if is_correct:
            score += 1

        results.append({
            "question": q["question"],
            "options": q["options"],
            "correct_answer": q["correct_answer"],
            "user_answer": user_answer,
            "is_correct": is_correct,
            "explanation": q.get("explanation", ""),
        })

    return render_template(
        "results.html",
        results=results,
        score=score,
        total=len(questions),
        source_file=quiz["source_file"],
    )


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
