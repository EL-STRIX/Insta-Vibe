# Local Setup & Running on Localhost — InstaVibe

This guide walks you through setting up **InstaVibe** on your own machine and running it locally at `http://127.0.0.1:8000`.

---

## 1. Prerequisites

- **Python 3.11+** ([python.org](https://www.python.org/downloads/))
- **Git**
- **A free Groq API Key** from [console.groq.com](https://console.groq.com) *(required for real AI roasts; in `testing` mode or with `mock_*` keys, deterministic mock responses are used)*
- **Node.js** *(optional — only needed if you want to run `node --check` syntax checks on frontend JS files)*

---

## 2. Clone the Repository

```powershell
git clone <your-repo-url>
cd "Insta Vibe"
```

---

## 3. Create Virtual Environment & Install Dependencies

### Windows (PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
```

> **PowerShell tip:** If `Activate.ps1` is blocked by execution policy, you can either run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or skip activation and call `.venv\Scripts\python.exe` / `.venv\Scripts\uvicorn.exe` directly.

### macOS / Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
```

---

## 4. Configure Environment Variables

Copy `.env.example` to `.env`:

```powershell
cp .env.example .env
```

Open `.env` and update at least these values:
- `GROQ_API_KEY=` → paste your Groq API key
- `HASH_SALT=` → set any random secret string (used for privacy hashing)

*(By default, `DATABASE_URL=sqlite:///./instavibe.db` is already configured, so you do not need to install MySQL for local development.)*

---

## 5. Initialize the Database

Run Alembic migrations to create all tables in `instavibe.db`:

```powershell
# Windows:
.venv\Scripts\alembic.exe -c alembic.ini upgrade head

# macOS / Linux (with .venv activated):
alembic -c alembic.ini upgrade head
```

---

## 6. Run on Localhost (Two Terminals Required)

InstaVibe uses a **2-process architecture**:
1. **Web Server (`uvicorn` / `fastapi`)** — serves the frontend UI and REST API.
2. **Background Worker** — scrapes public Instagram grids, computes stats/radar scores, runs Groq AI synthesis, and executes the 24-hour auto-purge.

Open **two separate terminals** in the project root:

### Terminal 1 — Start the Web Server
**Windows:**
```powershell
.venv\Scripts\uvicorn.exe backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```
*(Alternative using FastAPI CLI: `.venv\Scripts\fastapi.exe dev backend\app\main.py --host 127.0.0.1 --port 8000`)*

**macOS / Linux:**
```bash
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Terminal 2 — Start the Background Worker
**Windows:**
```powershell
.venv\Scripts\python.exe -m backend.app.worker.main
```

**macOS / Linux:**
```bash
python -m backend.app.worker.main
```

---

## 7. Open in Browser & Verify

1. Open **http://127.0.0.1:8000** (or **http://localhost:8000**) in your browser.
2. Check health endpoint: **http://127.0.0.1:8000/health** → should return `{"status": "healthy"}`.
3. Run the verification suite anytime:

```powershell
.venv\Scripts\pytest.exe backend/tests -q
.venv\Scripts\ruff.exe check backend/app backend/tests
```

---

## 8. Common Troubleshooting

| Issue | Fix |
|---|---|
| `Address already in use` on port `8000` | Another `uvicorn` instance is already running. Close the old terminal or pass `--port 8001`. |
| Scan stays on `Queued` forever | Make sure **Terminal 2** (`python -m backend.app.worker.main`) is running. |
| `GROQ_API_KEY is required` error | Add your key to `.env` under `GROQ_API_KEY=...` (or use `APP_ENV=testing` for offline mock tests). |
| Instagram temporary block / rate limit | Built-in circuit breaker pauses upstream requests for `COOLDOWN_MINUTES` (default `15`). Wait a few minutes and retry. |
