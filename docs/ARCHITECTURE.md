# Krikbuzz Live — System Architecture

## Overview
Krikbuzz Live is a monolithic-modular real-time sports match centre combining FastAPI (async REST + native WebSockets), PostgreSQL (authoritative persistence), Redis (distributed pub/sub, rate limiting, and simulator leader election), Google Gemini (`google-genai` structured outputs), and a React + Vite PWA frontend behind a single Nginx origin.

```mermaid
flowchart TB
    User["Fan / Admin Browser (React PWA + Service Worker)"]
    Nginx["Nginx Reverse Proxy\nSingle Public Domain (:80 / :443)"]
    API1["FastAPI Instance #1\nREST + WS Manager"]
    API2["FastAPI Instance #2\nREST + WS Manager"]
    Sim["2s Cricket Simulator\n(Leader-Locked Writer)"]
    PG[("PostgreSQL\nMatches, Innings, Balls,\nPredictions, Chat, Commentary")]
    Redis[("Redis\nPub/Sub Fan-out +\nSliding-Window Rate Limit +\nLeader Lock")]
    Gemini["Google Gemini API\n(Moderation, Commentary,\nIntent Classification, Summary)"]

    User -->|"HTTPS /api/* & WSS /ws"| Nginx
    Nginx --> API1
    Nginx --> API2
    Sim -->|"SELECT ... FOR UPDATE + Monotonic seq"| PG
    Sim -->|"Publish ball/events"| Redis
    API1 <-->|"Pub/Sub + Rate Limit"| Redis
    API2 <-->|"Pub/Sub + Rate Limit"| Redis
    API1 --> PG
    API2 --> PG
    API1 -->|"Async Non-Blocking"| Gemini
```

## Core Subsystems

1. **Authoritative Cricket Engine & Simulator (`app/simulator/`)**:
   - Deterministic/weighted T20 state machine (`engine.py`) tracking runs, extras (wides, no-balls), wickets, strike rotation, partnerships, fall of wickets, CRR/RRR, target, and win/tie results.
   - Infinite auto-restart increments `game_cycle` while `last_seq` on `matches` remains strictly monotonic across restarts.
   - Multi-instance safety combines a Redis distributed leader lock (`SET NX EX`), PostgreSQL `SELECT ... FOR UPDATE` row locking, and `UNIQUE (match_id, seq)` on `balls`.

2. **Realtime WebSocket Engine (`app/websocket/manager.py`, `app/api/ws.py`)**:
   - Room-based fan-out with bounded per-client `asyncio.Queue(maxsize=512)` so slow consumers are isolated and never stall the simulator or other fans.
   - Race-free reconnect replay (`since=<seq>`): client buffers live broadcasts *before* querying PostgreSQL for `seq > since`, replays missed deliveries in ascending order, flushes buffered events with `seq > max_replayed_seq` deduplication, and transitions seamlessly to live streaming.

3. **Predictions & Idempotent Scoring (`app/services/prediction_service.py`)**:
   - Acquires the same per-match lock (`SELECT ... FOR UPDATE` + asyncio lock) as the simulator so a prediction for over `N` cannot race with ball 1 of over `N`.
   - Enforces `UNIQUE (match_id, game_cycle, user_id, innings_number, over_number)` and scores overs idempotently (`is_scored = False` guard + `scored_at` timestamp).

4. **AI Pipeline (`app/ai/`)**:
   - **Moderation**: Two-stage filter combining deterministic multilingual (English, Hindi, Hinglish, XSS) patterns with Gemini structured `ModerationDecision`, enforcing strict fallback during AI outages.
   - **Commentary & Innings Summaries**: Run in background `asyncio` tasks *after* DB commit and WS `ball` broadcast, with output validation, LRU caching, and factual templates.
   - **Ask the Match**: Intent classification via Gemini structured output + deterministic fallback; all statistics are computed solely by backend SQLAlchemy queries.
