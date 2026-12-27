# Krikbuzz Live — Testing & Load Validation Guide

## Backend Automated Test Suite
```powershell
cd backend
.venv\Scripts\python.exe -m pytest -v
```
Covers:
- `test_auth.py`: Health check, signup role enforcement (always `fan`), duplicate email conflict, Argon2id login, JWT validation.
- `test_cricket_engine.py`: Overs, CRR/RRR, strike rotation, wides/no-balls, maiden overs, 10-wicket innings completion.
- `test_simulator_api.py`: Match & balls endpoints, admin-only `/simulate`, innings transitions, automatic match restart with monotonic `seq`.
- `test_websocket.py`: Sequential streaming, reconnect `since=<seq>` replay, 25+ concurrent client zero-drop tests.
- `test_predictions.py`: Scoring math (`10/3/0`), over-start lock enforcement, duplicate rejection, idempotent scoring, leaderboard accuracy.
- `test_chat_moderation.py`: Auth guard, English/Hindi/Hinglish/XSS blocking (`422`), concurrent-safe `5/10s` rate limiting (`429`), AI outage strict fallback.
- `test_ai_features.py`: Grounded Ask-the-Match intents, unsupported question refusal, prompt injection defense, commentary & summary hallucination guards.
- `test_redis_pubsub.py`: Cross-instance event fan-out and distributed leader lock.
- `test_e2e_flows.py`: Full end-to-end user journey.

## Frontend Verification
```powershell
cd frontend
npm run typecheck
npm run build
```

## 50-Client WebSocket Load Test
Start the backend (e.g., on `http://127.0.0.1:8011`) and run:
```powershell
cd backend
.venv\Scripts\python.exe scripts\ws_load_test.py --ws-url ws://127.0.0.1:8011/ws --api-url http://127.0.0.1:8011 --clients 50 --deliveries 20
```
Measures expected vs received deliveries, missing/duplicate/out-of-order counts, avg/P95/max latency, and live mid-stream reconnect replay success.
