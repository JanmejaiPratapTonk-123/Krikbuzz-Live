# Krikbuzz Live — Technical Interview Walkthrough

This guide prepares you to clearly explain every architectural decision in Krikbuzz Live.

### 1. How a reconnecting fan receives every missed ball
Every delivery gets a unique, monotonically increasing integer `seq` per match stored in PostgreSQL before any broadcast happens. When a fan's WebSocket reconnects with `/ws?matchId=demo&since=100`, the server registers the client in the match room in **replay mode** *before* querying PostgreSQL. Any live deliveries generated while the DB query runs are temporarily placed in the client's `replay_buffer`. Next, the server queries `balls WHERE seq > 100 ORDER BY seq ASC`, sends `101..110` in order, then flushes `replay_buffer` skipping any ball with `seq <= last_sent_seq` (deduplication), and switches to live streaming. Zero gaps, zero duplicates.

### 2. How the AI is prevented from inventing statistics
Two layers prevent hallucinations:
- **Ask the Match**: Gemini only classifies the user's question into a fixed set of safe intents (e.g., `top_scorer`, `sixes_count`). Gemini never writes SQL and never computes numbers. Backend Python functions query PostgreSQL/SQLAlchemy directly and format the final numeric answer. Unsupported questions or prompt injections ("ignore previous instructions...") are refused cleanly.
- **Commentary & Innings Summaries**: Gemini receives only verified delivery/innings facts and uses Pydantic structured outputs. Output validators reject contradictions (e.g., claiming `"SIX!"` on a dot ball, or inventing numbers not present in the DB totals) and fall back to verified factual templates.

### 3. What becomes a bottleneck at 100,000 concurrent fans
1. **Single-process file descriptors & memory**: One Python process cannot hold 100,000 open WebSocket connections comfortably due to OS socket limits, per-connection queue RAM, and GIL/event-loop serialization of JSON encoding.
2. **PostgreSQL reconnect storms**: If all 100,000 fans reconnect simultaneously after a network blip, 100,000 `SELECT ... WHERE seq > ?` queries would hit PostgreSQL.
3. **Mitigation**: Scale WebSocket edge nodes horizontally behind a load balancer with Redis Pub/Sub, cache recent balls (`last 200 seq`) in Redis so reconnect replays avoid hitting PostgreSQL, and pre-serialize JSON once per broadcast instead of per client.

### 4. Why this technology stack was selected
- **FastAPI + Async SQLAlchemy**: Native async I/O handles thousands of concurrent WebSockets alongside REST endpoints with automatic Pydantic validation.
- **PostgreSQL + Alembic**: ACID transactions, row locks (`FOR UPDATE`), and unique constraints guarantee sequence integrity and race-free predictions.
- **Redis**: Fast in-memory Pub/Sub for multi-instance WebSocket fan-out, atomic Lua sliding-window rate limiting, and simulator leader election.
- **React + Vite + TypeScript + Tailwind + TanStack Query + Zustand**: Instant dev/build times, strict type safety, clean separation between server cache (TanStack Query) and real-time socket state (Zustand).
- **Google Gemini (`google-genai`)**: Native structured JSON schemas with fast async inference and straightforward fallback handling.

### 5. How prediction race conditions are prevented
Inside `POST /api/matches/{id}/predictions`, the backend acquires the same per-match lock (`SELECT ... FROM matches WHERE id = :id FOR UPDATE` on PostgreSQL + `asyncio.Lock`) used by the simulator when bowling a ball. Inside that serialized transaction, it checks whether any ball exists in `(match_id, game_cycle, innings, over)`. Thus, a prediction submission and the first ball of that over can never interleave. A database `UNIQUE (match_id, game_cycle, user_id, innings_number, over_number)` constraint provides a final safety net against duplicates.

### 6. How multiple simulator instances are prevented
1. **Redis distributed leader lock**: Before each 2-second tick, each backend instance tries `SET krikbuzz:sim:leader:demo <instance_id> NX EX 6` (or renews its own TTL via Lua). Only the leader generates balls.
2. **Database-level protection**: Even during a brief lock failover, `step_match_delivery` acquires `SELECT ... FOR UPDATE` on the `Match` row and `balls` enforces `UNIQUE (match_id, seq)`, making duplicate ball sequences physically impossible.

### 7. How AI failures are handled
Every Gemini call has a strict `asyncio.wait_for` timeout and structured error handling:
- **Live streaming**: AI runs in background `asyncio` tasks *after* DB commit and WS `ball` broadcast, so an AI outage never delays the 2-second ball feed.
- **Commentary & Summaries**: Falls back to deterministic cricket templates built from verified DB facts.
- **Ask the Match**: Falls back to deterministic keyword intent classification and DB queries.
- **Chat Moderation**: Never silently bypasses moderation — enforces the deterministic English/Hindi/Hinglish profanity, threat, XSS, and strict spam filter during an AI outage.

### 8. How the system can scale horizontally
Stateless REST endpoints and WebSocket rooms scale across multiple FastAPI containers behind Nginx/ALB. Each container subscribes to `krikbuzz:match:*` on Redis Pub/Sub. Whichever container holds the Redis leader lock writes the next ball to PostgreSQL and publishes the event to Redis; all containers fan out the event to their locally connected WebSocket clients. Database-backed `since=<seq>` replay remains authoritative across restarts and instance switches.

### 9. How authentication and authorization work
Passwords are hashed with **Argon2id** (`argon2-cffi`). Login/signup issues signed **JWT** tokens (`PyJWT`) carrying `sub`, `email`, `name`, and `role`. Public `/api/auth/signup` hardcodes `role="fan"` and ignores any client-supplied role. Admin accounts are provisioned securely via environment variables (`ADMIN_EMAIL`, `ADMIN_PASSWORD`). Protected routes use FastAPI dependencies (`get_current_user`, `require_admin`) to enforce `401 Unauthorized` and `403 Forbidden` server-side.

### 10. How database consistency is maintained
- Every ball, innings score update, and over-end prediction scoring commit atomically in one PostgreSQL transaction *before* broadcasting to WebSockets.
- Unique constraints prevent duplicate `seq` numbers (`uq_ball_match_seq`), duplicate innings (`uq_innings_cycle_num`), and duplicate predictions (`uq_prediction_cycle_user_over`).
- Prediction scoring checks `is_scored == False` and sets `scored_at` inside the transaction so points can never be awarded twice.
