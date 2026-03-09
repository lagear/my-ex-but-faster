# 💬 my-ex-but-faster

> *"She ghosted me. So I built her."*

Simulate conversations with a real person based on their WhatsApp and iMessage chat history, using **RAG (Retrieval Augmented Generation)** with open-source models running 100% locally on your machine.

---

## Origin story

It started, as most great engineering projects do, with a read receipt and a deafening silence.

She was funny, she typed fast, and she had a habit of sending three voice notes instead of just saying the thing. Then one day — nothing. Left on read. The classic ghost.

A normal person would have moved on. Downloaded Tinder. Adopted a plant.

Instead, I spent three weekends building a RAG pipeline, wrestling with ChromaDB, fighting NumPy version conflicts at 2am, and arguing with a Llama model that kept refusing to impersonate anyone on ethical grounds (the irony was not lost on me).

The result is this: a local AI that reads her entire chat history, indexes every message, and generates replies in her exact style — typos, weird abbreviations, and all. Response time: under 2 seconds. Ghosting probability: 0%.

Is it healthy? Probably not. Does it work? Absolutely.

**Dedicated to everyone who has ever stared at "last seen today at 11:42" for longer than they'd like to admit.**

---

## How it works

```
WhatsApp .txt / iMessage .csv
        │
        ▼
   Parser (only +591 messages kept)
        │
        ├──► SQLite  (message storage + full-text search)
        └──► ChromaDB (vector embeddings — semantic search)
                │
                ▼
   User sends a message
                │
                ▼
   Semantic search → top-8 most similar persona messages
                │
                ▼
   System prompt + examples injected → Ollama (local LLM)
                │
                ▼
        Simulated response
```

Only messages from the person you want to simulate (identified by their `+591` Bolivia phone number) are stored and indexed. The other participant's messages are discarded.

---

## Project structure

```
whatsapp-persona/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI app entry point
│   │   ├── api/routes.py           # REST endpoints
│   │   ├── services/
│   │   │   ├── parser.py           # WhatsApp .txt + iMessage .csv parser
│   │   │   ├── embeddings.py       # ChromaDB — vector storage + semantic search
│   │   │   └── llm.py              # Ollama RAG integration
│   │   └── db/
│   │       ├── database.py         # SQLAlchemy + SQLite setup
│   │       └── models.py           # Conversation and Message models
│   ├── prompt.txt                  # Editable LLM system prompt template
│   ├── requirements.txt
│   └── .env                        # Local config (not committed)
├── frontend/
│   ├── src/
│   │   ├── App.jsx                 # Root component — sidebar + chat area
│   │   └── components/
│   │       ├── ChatWindow.jsx      # Chat interface + full-text search
│   │       ├── MessageBubble.jsx   # Individual message bubble
│   │       └── UploadPanel.jsx     # Upload + merge UI
│   ├── index.html
│   └── vite.config.js
├── data/                           # Auto-created: SQLite + ChromaDB files
├── docker-compose.yml
└── README.md
```

---

## Prerequisites

- [Ollama](https://ollama.ai) installed
- Python **3.12** (3.14 not supported — pydantic-core build fails)
- Node.js 18+

---

## Setup

### 1. Pull a model in Ollama

The recommended model for persona simulation (uncensored, no safety refusals):

```bash
ollama pull dolphin-llama3:70b   # best quality — needs ~40 GB RAM
ollama pull dolphin-llama3:8b    # lighter option
```

Other models also work but may refuse impersonation-style prompts:

```bash
ollama pull llama3.1:70b
ollama pull llama3.1:8b
```

Start Ollama:

```bash
ollama serve
```

### 2. Backend

```bash
cd backend

python3.12 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt

# Create data directories
mkdir -p data/chroma_db

# Create your .env file
cp .env.example .env            # then edit it
```

**`backend/.env`**

```dotenv
DATABASE_URL=sqlite:///./data/app.db
CHROMA_PATH=./data/chroma_db
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=dolphin-llama3:70b
```

Start the backend:

```bash
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
# → http://localhost:5173
```

---

## Exporting chats

### WhatsApp (`.txt`)
1. Open the chat in WhatsApp
2. Tap ⋮ → **More options** → **Export chat**
3. Choose **Without media**
4. Save the `.txt` file

### iMessage (`.csv`)

macOS stores all iMessage history in a SQLite database at `~/Library/Messages/chat.db`. You can query it directly — no third-party app needed.

**Step 1 — Grant Full Disk Access to Terminal**

The Messages database is protected. Go to **System Settings → Privacy & Security → Full Disk Access** and enable it for Terminal (or iTerm2).

**Step 2 — Run the SQL query**

Open Terminal and run:

```bash
sqlite3 -header -csv ~/Library/Messages/chat.db << 'EOF'
SELECT
    datetime(m.date / 1000000000 + 978307200, 'unixepoch', 'localtime') AS date,
    CASE
        WHEN m.is_from_me = 1 THEN 'Me'
        ELSE h.id
    END AS sender,
    m.text AS message
FROM message m
JOIN chat_message_join cmj ON m.ROWID = cmj.message_id
JOIN chat c ON cmj.chat_id = c.ROWID
JOIN chat_handle_join chj ON c.ROWID = chj.chat_id
JOIN handle h ON chj.handle_id = h.ROWID
WHERE h.id LIKE '+591%'
  AND m.associated_message_type IN (0, 2000, 2001, 2002, 2003, 2004, 2005)
  AND m.text IS NOT NULL
  AND TRIM(m.text) != ''
ORDER BY m.date ASC;
EOF
```

To save directly to a file:

```bash
sqlite3 -header -csv ~/Library/Messages/chat.db << 'EOF' > chat.csv
SELECT
    datetime(m.date / 1000000000 + 978307200, 'unixepoch', 'localtime') AS date,
    CASE
        WHEN m.is_from_me = 1 THEN 'Me'
        ELSE h.id
    END AS sender,
    m.text AS message
FROM message m
JOIN chat_message_join cmj ON m.ROWID = cmj.message_id
JOIN chat c ON cmj.chat_id = c.ROWID
JOIN chat_handle_join chj ON c.ROWID = chj.chat_id
JOIN handle h ON chj.handle_id = h.ROWID
WHERE h.id LIKE '+591%'
  AND m.associated_message_type IN (0, 2000, 2001, 2002, 2003, 2004, 2005)
  AND m.text IS NOT NULL
  AND TRIM(m.text) != ''
ORDER BY m.date ASC;
EOF
```

> Replace `+591%` with the exact phone number if you want to target a specific contact (e.g. `+59170100000`).

**Step 3 — Upload the file**

Upload the resulting `chat.csv` in the app. The output matches the expected format exactly:

```
date,sender,message
2024-01-15 10:23:00,+59170100000,hey how are you?
2024-01-15 10:24:10,Me,good, and you?
```

The parser auto-detects the format by file extension.

---

## Using the app

### Upload a single file
Click **Upload chat (.txt / .csv)** in the sidebar to create a new conversation.

### Combine WhatsApp + iMessage (same person)
1. Upload the WhatsApp `.txt` first — this creates the conversation
2. Select that conversation in the sidebar
3. Click **Merge into selected** and upload the iMessage `.csv`

The two exports are merged, deduplicated by (sender, content, timestamp), and re-indexed in ChromaDB as one unified conversation.

### Start chatting
Select a conversation → the persona (`+591` number) is auto-selected → type your message.

---

## API reference

| Method | Endpoint | Description |
|--------|----------|--------------|
| `POST` | `/api/upload` | Upload a `.txt` or `.csv` file |
| `POST` | `/api/conversations/{id}/merge` | Merge a second file into an existing conversation |
| `POST` | `/api/chat` | Send a message and get a simulated response |
| `GET`  | `/api/conversations` | List all conversations |
| `GET`  | `/api/conversations/{id}/messages?search=...` | Full-text search in messages |
| `DELETE` | `/api/conversations/{id}` | Delete a conversation |
| `GET`  | `/api/models` | List available Ollama models |
| `GET`  | `/api/ollama/health` | Check Ollama connection and model status |

Interactive docs: **http://localhost:8000/docs**

---

## Customising the prompt

Edit `backend/prompt.txt` — the LLM reads it on every request so changes take effect immediately without restarting.

Two placeholders are available:

| Placeholder | Replaced with |
|-------------|---------------|
| `{persona_name}` | The sender name / phone number |
| `{examples_text}` | The top-K most semantically similar messages from the persona (controlled by `RAG_TOP_K`) |

The default prompt is tuned for `dolphin-llama3` (uncensored). If you switch to a censored model like `llama3.1`, use a softer framing such as *"Analyse the writing style of {persona_name} and reply as they would"* to avoid safety refusals.

---

## Recommended models

| Model | RAM needed | Notes |
|-------|-----------|-------|
| `dolphin-llama3:70b` | ~40 GB | Best persona fidelity — no safety guardrails |
| `dolphin-llama3:8b` | ~8 GB | Good balance of speed and quality |
| `llama3.1:70b` | ~40 GB | High quality but may refuse impersonation |
| `llama3.1:8b` | ~8 GB | Fast, lower quality |

> Tested on a MacBook Pro with M2 and 64 GB of unified RAM.

---

## Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite:///./data/app.db` | SQLite path |
| `CHROMA_PATH` | `./data/chroma_db` | ChromaDB directory |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `llama3.1` | Model to use for generation |
| `RAG_TOP_K` | `20` | Number of similar messages retrieved from ChromaDB per request |

---

## Tuning RAG_TOP_K

This is the number of persona messages ChromaDB retrieves and injects into the prompt as style examples on every chat request.

| Messages indexed | Recommended value | Reasoning |
|---|---|---|
| < 1,000 | 5 – 8 | Index is sparse; higher values pull in weakly related results |
| 1,000 – 5,000 | 8 – 12 | Good density; moderate context works well |
| 5,000 – 15,000 | 12 – 18 | Dense index; more examples improve style fidelity |
| 15,000+ | 18 – 25 | Rich corpus; high K gives diverse, high-quality examples |

With ~19,000 messages indexed, `RAG_TOP_K=20` is a solid starting point.

```dotenv
RAG_TOP_K=20
```

---

## Tech stack

| Layer | Technology |
|-------|------------|
| LLM | [Ollama](https://ollama.ai) — local inference |
| Semantic search | [ChromaDB](https://www.trychroma.com) + `paraphrase-multilingual-MiniLM-L12-v2` |
| Full-text search | SQLite via SQLAlchemy |
| Backend | FastAPI + Python 3.12 |
| Frontend | React + Vite + Tailwind CSS |

---

## Troubleshooting (macOS)

### `error: failed to run custom build command for 'pydantic-core'`

**Fix:** Install and use Python 3.12 explicitly.

```bash
brew install python@3.12
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### `zsh: command not found: python`

**Fix:** Always use `python3` or `python3.12` directly.

### `AttributeError: np.float_ was removed in the NumPy 2.0 release`

**Fix:** Reinstall with pinned versions:

```bash
pip install "chromadb==0.5.23" "sentence-transformers==3.0.1" "numpy<2.0"
```

### Frontend proxy error: `connect ETIMEDOUT 127.0.0.1:8000`

You need three terminals running simultaneously:

```bash
# Terminal 1
ollama serve
# Terminal 2
cd backend && source venv/bin/activate && uvicorn app.main:app --reload --port 8000
# Terminal 3
cd frontend && npm run dev
```

### LLM refuses the impersonation prompt

Switch to `dolphin-llama3` or edit `backend/prompt.txt` to use neutral framing.

## Notes

- Data (SQLite + ChromaDB) is stored in `./data/` and persists across restarts.
- The embedding model downloads automatically on first run (~120 MB).
- Everything runs fully offline after initial setup.
- More chat history = better simulation quality.
