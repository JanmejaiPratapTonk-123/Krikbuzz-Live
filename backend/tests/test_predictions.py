import pytest
from httpx import AsyncClient

from app.core.database import session_scope
from app.services.match_service import step_match_delivery
from app.services.prediction_service import calculate_prediction_points, score_over_predictions
from app.simulator.engine import DeliveryOutcome


def test_prediction_scoring_math():
    assert calculate_prediction_points("0-5", 3) == (10, "0-5")
    assert calculate_prediction_points("6-10", 5) == (3, "0-5")
    assert calculate_prediction_points("11+", 4) == (0, "0-5")
    assert calculate_prediction_points("6-10", 8) == (10, "6-10")
    assert calculate_prediction_points("11+", 9) == (3, "6-10")
    assert calculate_prediction_points("11+", 15) == (10, "11+")


@pytest.mark.asyncio
async def test_predictions_locking_duplicate_and_scoring(client: AsyncClient, fan_token: str):
    # Create second fan
    fan2_res = await client.post(
        "/api/auth/signup",
        json={"email": "fan2@example.com", "password": "Password123!", "name": "Fan Two"},
    )
    fan2_token = fan2_res.json()["token"]

    # Unauthenticated rejected
    unauth = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "6-10"},
    )
    assert unauth.status_code == 401

    # Invalid bucket rejected
    bad_bucket = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "20+"},
        headers={"Authorization": f"Bearer {fan_token}"},
    )
    assert bad_bucket.status_code == 422

    # Fan 1 predicts over 1 = "6-10", Fan 2 predicts over 1 = "0-5"
    p1 = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "6-10"},
        headers={"Authorization": f"Bearer {fan_token}"},
    )
    assert p1.status_code == 201

    # Duplicate prediction rejected
    dup = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "11+"},
        headers={"Authorization": f"Bearer {fan_token}"},
    )
    assert dup.status_code == 409

    p2 = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "0-5"},
        headers={"Authorization": f"Bearer {fan2_token}"},
    )
    assert p2.status_code == 201

    # Bowl ball 1 of over 1 (2 runs) -> over 1 is now LOCKED
    async with session_scope() as session:
        await step_match_delivery(
            session, "demo", outcome=DeliveryOutcome(runs_off_bat=2), broadcast=False
        )

    fan3_res = await client.post(
        "/api/auth/signup",
        json={"email": "fan3@example.com", "password": "Password123!", "name": "Fan Three"},
    )
    fan3_token = fan3_res.json()["token"]

    late = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "6-10"},
        headers={"Authorization": f"Bearer {fan3_token}"},
    )
    assert late.status_code == 409

    # Bowl remaining 5 balls of over 1: 1+1+1+1+1 = 5 + 2 = 7 runs total -> bucket "6-10"
    async with session_scope() as session:
        for _ in range(5):
            await step_match_delivery(
                session, "demo", outcome=DeliveryOutcome(runs_off_bat=1), broadcast=False
            )

    # Idempotency check: re-running score_over_predictions does not double-award
    async with session_scope() as session:
        ev = await score_over_predictions(session, "demo", 1, 1, 1, 7)
        assert ev is None

    lb = await client.get(
        "/api/matches/demo/leaderboard",
        headers={"Authorization": f"Bearer {fan_token}"},
    )
    assert lb.status_code == 200
    data = lb.json()
    assert len(data["entries"]) == 2
    assert data["entries"][0]["name"] == "Test Fan"
    assert data["entries"][0]["total_points"] == 10
    assert data["entries"][0]["accuracy_pct"] == 100.0
    assert data["entries"][1]["name"] == "Fan Two"
    assert data["entries"][1]["total_points"] == 3
    assert data["entries"][1]["accuracy_pct"] == 0.0
    assert data["current_user"]["rank"] == 1
    assert data["upcoming"]["over"] == 2
