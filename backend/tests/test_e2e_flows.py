import pytest
from httpx import AsyncClient

from app.core.database import session_scope
from app.services.match_service import step_match_delivery
from app.simulator.engine import DeliveryOutcome


@pytest.mark.asyncio
async def test_end_to_end_fan_journey(client: AsyncClient):
    # 1. Health check
    assert (await client.get("/api/health")).json() == {"status": "ok"}

    # 2. Fan signup & login
    signup = await client.post(
        "/api/auth/signup",
        json={"email": "e2efan@example.com", "password": "StrongPass123!", "name": "E2E Fan"},
    )
    assert signup.status_code == 201
    token = signup.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 3. Inspect match & predict Over 1 = "11+"
    match_res = await client.get("/api/matches/demo")
    assert match_res.status_code == 200
    assert match_res.json()["id"] == "demo"

    pred = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "11+"},
        headers=headers,
    )
    assert pred.status_code == 201

    # 4. Bowl 6 legal deliveries totaling 14 runs (6 + 4 + 1 + 1 + 2 + 0)
    for r in [6, 4, 1, 1, 2, 0]:
        async with session_scope() as session:
            await step_match_delivery(
                session, "demo", outcome=DeliveryOutcome(runs_off_bat=r), broadcast=False
            )

    # 5. Verify balls?since=2 returns 3..6
    balls = (await client.get("/api/matches/demo/balls?since=2")).json()["balls"]
    assert [b["seq"] for b in balls] == [3, 4, 5, 6]

    # 6. Verify leaderboard scored 10 pts for E2E Fan
    lb = (await client.get("/api/matches/demo/leaderboard", headers=headers)).json()
    assert lb["current_user"]["total_points"] == 10
    assert lb["current_user"]["accuracy_pct"] == 100.0

    # 7. Post valid fan chat & ask match
    chat = await client.post(
        "/api/matches/demo/chat",
        json={"text": "What a start by Rohit and Jaiswal!"},
        headers=headers,
    )
    assert chat.status_code == 201

    ask = await client.post(
        "/api/matches/demo/ask",
        json={"question": "How many sixes have been hit?"},
    )
    assert ask.status_code == 200
    assert "1 six" in ask.json()["answer"]

    # 8. Subscribe push preferences
    push_sub = await client.post(
        "/api/push/subscribe",
        json={
            "endpoint": "https://push.example.com/sub/e2e-1",
            "keys": {"p256dh": "BTestKey1234567890", "auth": "AuthSecret123"},
            "match_id": "demo",
            "notify_wickets": True,
            "notify_innings": True,
        },
        headers=headers,
    )
    assert push_sub.status_code == 201
    assert push_sub.json()["subscribed"] is True
