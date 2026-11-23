# InstaVibe

InstaVibe is an entertainment-first Instagram vibe-check web app. Given a public Instagram handle, it produces an evidence-based archetype, vibe score, Gen-Z roast, strengths, flags, deterministic stats, quests, and an on-demand coach-style Profile Review.

## Free-Only Policy
- Free, open-source stack throughout (FastAPI, MySQL, vanilla JS, Instaloader, Groq free-tier API).
- No paid dependencies, no proxies, no credit card required.
- Uses public data only; never asks for Instagram credentials.
- Instagram terms note: automated collection may conflict with Instagram's terms and datacenter IPs are often blocked. InstaVibe gracefully degrades to cached or demo results.

## Quick Start (Local)

1. **Clone & Setup:**
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # macOS/Linux:
   source .venv/bin/activate
   pip install -r backend/requirements.txt
   ```

2. **Environment Configuration:**
   ```bash
   cp .env.example .env
   # Set DEMO_MODE=true for testing without Instagram or Groq keys
   ```

3. **Run API & Worker:**
   ```bash
   # Terminal 1 (API):
   uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload

   # Terminal 2 (Worker):
   python -m backend.app.worker.worker
   ```

4. **Visit:**
   Open `http://localhost:8000` in your browser.

## Running with Docker Compose
```bash
docker compose up -d
```
