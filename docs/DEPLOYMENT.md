# Krikbuzz Live — Deployment Guide

## Recommended Single-Domain Architecture
Deploy behind a single public domain (e.g., Nginx / Caddy / cloud reverse proxy) so:
- `/` serves the Vite static PWA bundle (including `/sw.js` with `Cache-Control: no-cache`)
- `/api/*` proxies to FastAPI (`uvicorn`)
- `/ws` proxies WebSockets (`Upgrade` + `Connection: upgrade` with long read timeouts)

Because Krikbuzz Live runs a continuous 2-second match simulator and stateful WebSocket rooms, choose an **always-on container host** (such as Render Web Service, Railway, Fly.io, or a VPS with Docker Compose) rather than serverless functions.

## Database: Supabase PostgreSQL
1. Create a Supabase project and copy the **Session Pooler** or direct PostgreSQL connection string.
2. Format `DATABASE_URL` as:
   ```text
   postgresql+asyncpg://postgres.<project-ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres
   ```
   (`app/core/database.py` automatically disables `statement_cache_size` when `pooler.supabase.com` is detected.)
3. Run migrations before starting the server:
   ```bash
   cd backend
   alembic upgrade head
   ```

## Docker Compose (Production-Like Local or VPS)
1. Set environment variables (e.g., `.env` at repo root):
   - `JWT_SECRET` (32+ random characters)
   - `GEMINI_API_KEY` (optional; falls back cleanly if unset)
   - `ADMIN_EMAIL` & `ADMIN_PASSWORD` (to provision admin account securely on startup)
2. Start all services:
   ```bash
   docker compose up -d --build
   ```
3. Access the entire platform on `http://localhost` (frontend + `/api/*` + `/ws`).

## Windows PowerShell Local Development Setup
```powershell
# 1. Backend setup
cd backend
uv venv .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
Copy-Item .env.example .env
# Edit .env if using local Postgres/Redis, or leave DATABASE_URL unset for zero-daemon SQLite dev
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# 2. Frontend setup (in a second PowerShell terminal)
cd frontend
npm install
npm run dev
```
Then open `http://localhost:5173`.
