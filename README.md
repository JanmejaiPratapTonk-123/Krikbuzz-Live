# Krikbuzz Live

AI-powered, mobile-first real-time cricket match centre featuring a continuous 2-second India vs Australia T20 simulator, race-free WebSocket reconnect replay, over-based predictions with a live leaderboard, AI-moderated fan chat, grounded Gemini AI commentary & match Q&A, and PWA/Voice/Push bonus features.

---

## Features
- **Always-Live T20 Match (`demo`)**: Realistic India vs Australia simulation ticking every 2 seconds with wides, no-balls, boundaries, wickets, strike rotation, CRR/RRR, partnerships, fall of wickets, innings transitions, and infinite restarts (`game_cycle` increments while `seq` remains strictly monotonic).
- **Race-Free Realtime WebSockets**: Room-based delivery within `<1s`, bounded per-client queues, slow-client isolation, and watermark-deduplicated `/ws?matchId=demo&since=<seq>` reconnect replay.
- **Over Predictions & Live Leaderboard**: Predict `0-5`, `6-10`, or `11+` runs before an over starts; atomic lock prevents late bets; idempotent `10 / 3 / 0` scoring with live accuracy rankings.
- **Moderated Fan Chat**: Concurrent-safe `5 messages / 10s` sliding-window rate limiter (`429`), XSS protection, and two-stage English/Hindi/Hinglish + Gemini AI moderation (`422`).
- **Grounded Gemini AI Suite**: Non-blocking async ball-by-ball commentary (with caching & factual fallbacks), grounded Ask the Match Q&A (refusing off-topic queries & prompt injections), and 3-highlight AI innings summaries.
- **Bonus Features**: Installable PWA with offline cached scorecard & auto-resync, Voice Ask the Match (Web Speech API + optional spoken replies), and Web Push wicket notifications.

---

## Technology Stack
- **Frontend**: React 19, Vite, TypeScript, Tailwind CSS, Lucide React, TanStack Query, Zustand, Native WebSockets, Service Worker PWA
- **Backend**: Python 3.11+ (tested on 3.14), FastAPI, SQLAlchemy 2.0 Async, PostgreSQL (`asyncpg`), Alembic, Pydantic, PyJWT, Argon2id (`argon2-cffi`), `google-genai`, `pywebpush`
- **Infrastructure**: Supabase-compatible PostgreSQL, Redis Pub/Sub & Rate Limiting, Docker, Docker Compose, Nginx, GitHub Actions CI, `pytest`, `httpx`

---

## Architecture

```mermaid
flowchart LR
    Browser["React + Vite PWA\n(Native WS + TanStack Query + Zustand)"] -->|"REST /api/* & WS /ws"| Nginx["Nginx Reverse Proxy\n(Single Public Origin)"]
    Nginx --> API["FastAPI Backend\n(Async SQLAlchemy + WS Rooms)"]
    Sim["2s T20 Simulator\n(Leader-Locked)"] --> DB[("PostgreSQL\nAuthoritative State + Seq Replay")]
    API --> DB
    API <--> Redis[("Redis\nPub/Sub + Rate Limits + Leader Lock")]
    API --> Gemini["Google Gemini\n(google-genai Structured Outputs)"]
```

---

## Repository Structure
```text
Krikbuzz-Live/
├── .github/workflows/ci.yml
├── docker-compose.yml
├── PROGRESS.md
├── backend/
│   ├── alembic/                  # Database migrations
│   ├── app/
│   │   ├── ai/                   # Gemini client, moderation, commentary, ask_match, summary
│   │   ├── api/                  # REST & WebSocket endpoints
│   │   ├── core/                 # Settings, DB, security, logging, exceptions
│   │   ├── models/               # SQLAlchemy 2.0 ORM models
│   │   ├── schemas/              # Pydantic request/response contracts
│   │   ├── services/             # Auth, match, prediction, chat, pubsub, push, rate limiter
│   │   ├── simulator/            # T20 engine, India/Australia seed, 2s runner
│   │   ├── websocket/            # Room manager + race-free replay
│   │   └── main.py
│   ├── scripts/ws_load_test.py   # 50-client WS load & reconnect benchmark
│   ├── tests/                    # Automated pytest suite
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── public/                   # PWA manifest, Service Worker, SVG icons
│   ├── src/
│   │   ├── components/           # ScoreHero, Commentary, Scorecard, Predictions, Chat, Ask, Analytics
│   │   ├── hooks/                # Native WebSocket reconnect hook
│   │   ├── services/             # API client + offline snapshot cache
│   │   ├── stores/               # Zustand auth, theme, and live match stores
│   │   └── types/
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
└── docs/
    ├── ARCHITECTURE.md
    ├── API.md
    ├── DEPLOYMENT.md
    ├── TESTING.md
    └── WALKTHROUGH.md
```

---

## Local Setup (Windows PowerShell)

### 1. Backend
```powershell
cd backend
uv venv .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
Copy-Item .env.example .env
# Optional: set DATABASE_URL, REDIS_URL, GEMINI_API_KEY, ADMIN_EMAIL, ADMIN_PASSWORD in .env
# Leave DATABASE_URL unset or sqlite+aiosqlite for zero-daemon local development
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### 2. Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 3. Docker Compose (PostgreSQL + Redis + Backend + Frontend/Nginx)
```powershell
docker compose up -d --build
```
Open `http://localhost`.

---

## Environment Variables
See [`backend/.env.example`](backend/.env.example) for all variables:
- `DATABASE_URL`: PostgreSQL (`postgresql+asyncpg://...`) or SQLite async URL.
- `REDIS_URL`: Redis connection URL (optional for single-instance local dev).
- `JWT_SECRET`: Strong signing secret (32+ chars).
- `GEMINI_API_KEY` & `GEMINI_MODEL`: Google Gemini API key and model name (default `gemini-2.5-flash`).
- `ADMIN_EMAIL` & `ADMIN_PASSWORD`: Optional startup admin provisioning.
- `SIMULATOR_ENABLED`, `SIMULATOR_INTERVAL_SECONDS`, `SIMULATOR_MATCH_ID`: Simulator controls (`2.0`s, `demo`).
- `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_CLAIMS_EMAIL`: Optional Web Push keys.

---

## Documentation
- [Architecture Guide](docs/ARCHITECTURE.md)
- [API & WebSocket Reference](docs/API.md)
- [Testing & Load Benchmark](docs/TESTING.md)
- [Deployment Guide](docs/DEPLOYMENT.md)
- [Interview Walkthrough](docs/WALKTHROUGH.md)

---

## Known Limitations & Future Improvements
- **In-memory fallback**: Single-instance local development without Redis uses in-memory pub/sub and rate limiting; multi-instance deployments require Redis.
- **Scale beyond 10k WS fans**: Adding Redis-cached recent ball replay and dedicated WebSocket edge gateways avoids database reads during mass reconnect storms.
- **Future**: Multi-match tournament selector, player head-to-head stats, and live wagon-wheel visualizations.

Licensed under the [MIT License](LICENSE).
