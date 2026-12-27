import pytest
from httpx import AsyncClient

from app.core.database import session_scope
from app.services.match_service import step_match_delivery
from app.simulator.engine import DeliveryOutcome


@pytest.mark.asyncio
async def test_matches_and_balls_endpoints(client: AsyncClient, admin_token: str, fan_token: str):
    res = await client.get("/api/matches")
    assert res.status_code == 200
    matches = res.json()["matches"]
    assert len(matches) == 1
    assert matches[0]["id"] == "demo"

    # Fan cannot simulate
    forbidden = await client.post(
        "/api/matches/demo/simulate",
        headers={"Authorization": f"Bearer {fan_token}"},
    )
    assert forbidden.status_code == 403

    # Unauthenticated cannot simulate
    unauth = await client.post("/api/matches/demo/simulate")
    assert unauth.status_code == 401

    # Admin simulates 3 deliveries
    sim = await client.post(
        "/api/matches/demo/simulate",
        json={"steps": 3},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert sim.status_code == 200
    assert sim.json()["simulated"] == 3
    seqs = [b["seq"] for b in sim.json()["balls"]]
    assert seqs == [1, 2, 3]

    balls_res = await client.get("/api/matches/demo/balls?since=1")
    assert balls_res.status_code == 200
    returned_seqs = [b["seq"] for b in balls_res.json()["balls"]]
    assert returned_seqs == [2, 3]


@pytest.mark.asyncio
async def test_innings_transition_and_match_restart_preserves_seq(client: AsyncClient):
    # Drive innings 1 to completion via 10 wickets
    async with session_scope() as session:
        for _ in range(10):
            await step_match_delivery(
                session,
                "demo",
                outcome=DeliveryOutcome(is_wicket=True, wicket_type="bowled"),
                broadcast=False,
            )

    detail = (await client.get("/api/matches/demo")).json()
    assert detail["current_innings"] == 2
    assert detail["target_runs"] == 1
    assert detail["last_seq"] == 10
    assert detail["game_cycle"] == 1

    # Second innings chases target=1 with a single 4 -> match completes
    async with session_scope() as session:
        await step_match_delivery(
            session,
            "demo",
            outcome=DeliveryOutcome(runs_off_bat=4),
            broadcast=False,
        )

    detail_done = (await client.get("/api/matches/demo")).json()
    assert detail_done["status"] == "completed"
    assert detail_done["last_seq"] == 11
    assert "won by 10 wickets" in detail_done["result_text"]

    # Next delivery triggers automatic match restart into game_cycle=2, seq=12!
    async with session_scope() as session:
        res = await step_match_delivery(
            session,
            "demo",
            outcome=DeliveryOutcome(runs_off_bat=6),
            broadcast=False,
        )
    assert res["ball"].seq == 12
    assert res["ball"].game_cycle == 2
    assert any(ev["type"] == "match_restart" for ev in res["events"])

    detail_restarted = (await client.get("/api/matches/demo")).json()
    assert detail_restarted["status"] == "live"
    assert detail_restarted["game_cycle"] == 2
    assert detail_restarted["last_seq"] == 12
