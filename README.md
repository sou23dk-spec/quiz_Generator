# AI-Powered Quiz Generator

Upload a document (PDF / DOCX / TXT) and get back multiple-choice questions
with 4 options and the correct answer marked — generated entirely by a
**local** LLM through Ollama. No cloud API key required.

## How it works

```
Upload → extract text → chunk it → embed chunks (Ollama) → store in
Chroma (vector DB) → retrieve relevant chunks → prompt local LLM →
parse JSON questions → render quiz in browser → grade on submit
```

| Layer            | Tool                                   |
|-------------------|-----------------------------------------|
| LLM               | Ollama (runs on your machine)          |
| Orchestration     | LangChain                              |
| Vector database   | Chroma (local, file-based)             |
| Embeddings        | Ollama embedding model (`nomic-embed-text`) |
| Web app           | Flask + Jinja2 templates + vanilla CSS/JS |

## About API keys — you don't need one

Your trading agent project used **Groq** and **Tavily**, both cloud
services that require paid/free-tier API keys stored in `.env`.

This project is built around **Ollama** instead, which runs the LLM
*on your own computer* — there's no account, no API key, and no
per-token billing. The only things in `.env` are local configuration:

- `OLLAMA_BASE_URL` — address of your local Ollama server (default `http://localhost:11434`)
- `OLLAMA_MODEL` — which model to use for generating questions
- `OLLAMA_EMBED_MODEL` — which model to use for embeddings
- `FLASK_SECRET_KEY` — just a random string for signing session cookies, not a real "key"

If you'd rather use a cloud LLM (OpenAI, Groq, etc.) instead of Ollama
for better quality/speed, that's a small swap in `utils/quiz_generator.py`
and `utils/vector_store.py` — happy to do that version too if you want it.

## Setup

1. **Install Ollama** (one-time): https://ollama.com/download

2. **Pull the two models this app uses:**
   ```bash
   ollama pull llama3.1
   ollama pull nomic-embed-text
   ```

3. **Start the Ollama server** (if it isn't already running as a background service):
   ```bash
   ollama serve
   ```

4. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

5. **Copy the env file and adjust if needed:**
   ```bash
   cp .env.example .env
   ```

6. **Run the app:**
   ```bash
   python app.py
   ```
   Then open http://localhost:5000

## Project structure

```
quiz_generator/
├── app.py                     # Flask routes: upload, generate, take quiz, grade
├── requirements.txt
├── .env.example
├── utils/
│   ├── document_loader.py     # PDF/DOCX/TXT → text → chunks
│   ├── vector_store.py        # Chroma + Ollama embeddings
│   └── quiz_generator.py      # Prompts the local LLM, parses MCQ JSON
├── templates/
│   ├── index.html             # upload form
│   ├── quiz.html              # take the quiz
│   └── results.html           # graded results
├── static/
│   └── style.css
└── uploads/                   # temp storage, files deleted after processing
```

## Notes & things to tune

- **Model quality**: `llama3.1` (8B) gives decent MCQs; a larger model
  (e.g. `llama3.1:70b` if your hardware supports it) will give better
  question quality and more reliable JSON formatting.
- **Storage**: quizzes are kept in an in-memory Python dict (`QUIZZES`)
  in `app.py`. Restarting the server clears them. Swap in SQLite/Postgres
  for persistence if you need it.
- **Chunk retrieval**: `get_relevant_chunks()` uses a generic query to
  pull broadly relevant content. For very long documents you may want to
  generate questions per-section instead of from one retrieval pass.
