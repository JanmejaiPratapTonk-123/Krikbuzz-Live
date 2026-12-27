# Krikbuzz Live — API & WebSocket Reference

## Authentication
- `GET /api/health` -> `200 OK` `{"status": "ok"}`
- `POST /api/auth/signup` -> Body: `{"email", "password", "name"}` -> `201 Created` `{"token", "user"}` (always creates `role: "fan"`).
- `POST /api/auth/login` -> Body: `{"email", "password"}` -> `200 OK` `{"token", "user"}`.
- `GET /api/auth/me` -> Requires `Authorization: Bearer <token>`.

## Matches & Live Feed
- `GET /api/matches` -> `{"matches": [...]}`
- `GET /api/matches/{id}` -> Full match detail, current batters/bowler, recent balls, scorecards, and innings summaries.
- `GET /api/matches/{id}/scorecard` -> Full batting, bowling, extras, fall of wickets, and partnerships.
- `GET /api/matches/{id}/balls?since=<seq>` -> `{"balls": [...]}` containing every delivery with `seq > since` in ascending `seq` order.
- `POST /api/matches/{id}/simulate` -> **Admin only** (`role: "admin"`). Body: `{"steps": 1}`. Advances the match using the cricket engine and broadcasts events.

## Predictions & Leaderboard
- `POST /api/matches/{id}/predictions` (Bearer auth required)
  - Body: `{"innings": 1, "over": 5, "bucket": "6-10"}`
  - Allowed buckets: `"0-5"`, `"6-10"`, `"11+"`
  - Rejects duplicate predictions (`409`) or predictions after the over has started (`409`).
- `GET /api/matches/{id}/leaderboard` -> Ranked standings, accuracy %, current user rank, and upcoming prediction window.
- `GET /api/matches/{id}/predictions/me` (Bearer auth required) -> Authenticated fan's prediction history.

## Fan Chat & AI
- `GET /api/matches/{id}/chat` -> Recent approved chat messages.
- `POST /api/matches/{id}/chat` (Bearer auth required) -> Body: `{"text": "Great shot!"}`
  - Rate limit: max 5 messages per 10 seconds per user (`429 Too Many Requests`).
  - Moderation / XSS rejection: `422 Unprocessable Entity`.
- `POST /api/matches/{id}/ask` -> Body: `{"question": "Who is the top scorer?"}` -> `{"answer": "...", "intent": "...", "grounded": true, "suggested_questions": [...]}`.

## Web Push (Bonus)
- `GET /api/push/vapid-public-key`
- `POST /api/push/subscribe`
- `POST /api/push/unsubscribe`
- `PATCH /api/push/preferences`

## WebSocket Protocol
Connect to `/ws?matchId=demo&since=<seq>`:
- Omit `since` to stream from the current live sequence; pass `since=<seq>` to replay every missed ball (`seq > since`) in order and seamlessly continue with live updates.
- Event types:
  - `ball`: `{ "type": "ball", "seq": 123, ... }`
  - `commentary`: `{ "type": "commentary", "seq": 123, "text": "...", "source": "gemini|cached|template" }`
  - `chat`: `{ "type": "chat", "id": "...", "user_name": "...", "text": "...", "created_at": "..." }`
  - `leaderboard`: `{ "type": "leaderboard", "entries": [...] }`
  - `innings_end`: `{ "type": "innings_end", "innings": 1, "total_runs": ..., "target_runs": ... }`
  - `innings_summary`: `{ "type": "innings_summary", "innings": 1, "summary_text": "...", "highlights": [...] }`
  - `match_end`: `{ "type": "match_end", "result_text": "..." }`
  - `match_restart`: `{ "type": "match_restart", "game_cycle": 2, "last_seq": ... }`
  - `ping` / `pong` heartbeats.
