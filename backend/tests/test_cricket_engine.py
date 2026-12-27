import random

from app.simulator.engine import (
    DeliveryOutcome,
    apply_delivery,
    build_initial_innings_state,
    calculate_crr,
    calculate_rrr,
    format_overs,
)


def _sample_squad(prefix: str):
    return [
        {
            "id": f"{prefix}_{i}",
            "name": f"{prefix} Player {i}",
            "role": "bowler" if i >= 7 else ("allrounder" if i == 6 else "batter"),
            "batting_order": i,
            "batting_style": "Right-hand bat",
            "bowling_style": "Right-arm fast" if i >= 6 else "",
            "is_captain": i == 1,
            "is_keeper": i == 5,
        }
        for i in range(1, 12)
    ]


def test_overs_and_rates():
    assert format_overs(0) == "0.0"
    assert format_overs(5) == "0.5"
    assert format_overs(6) == "1.0"
    assert format_overs(120) == "20.0"
    assert calculate_crr(60, 36) == 10.0
    assert calculate_rrr(181, 121, 90, 20) == 12.0
    assert calculate_rrr(181, 181, 90, 20) == 0.0


def test_strike_rotation_extras_and_over_completion():
    bat_team = _sample_squad("IND")
    bowl_team = _sample_squad("AUS")
    state = build_initial_innings_state(bat_team, bowl_team)
    totals = {
        "total_runs": 0,
        "wickets": 0,
        "legal_balls": 0,
        "extras_total": 0,
        "wides": 0,
        "no_balls": 0,
    }

    # Ball 1: single -> striker rotates from IND_1 to IND_2
    r1 = apply_delivery(state, totals, DeliveryOutcome(runs_off_bat=1), bowl_team)
    assert r1["score_runs"] == 1
    assert state["striker_id"] == "IND_2"
    assert state["non_striker_id"] == "IND_1"

    # Wide -> legal_balls stays 1, strike does not change
    rw = apply_delivery(
        state, totals, DeliveryOutcome(extras=1, extra_type="wide", is_legal=False), bowl_team
    )
    assert rw["legal_ball_number"] == 1
    assert totals["wides"] == 1
    assert state["striker_id"] == "IND_2"

    # No-ball with 4 off bat -> +5 runs, legal_balls stays 1, IND_2 keeps strike
    rnb = apply_delivery(
        state,
        totals,
        DeliveryOutcome(runs_off_bat=4, extras=1, extra_type="noball", is_legal=False),
        bowl_team,
    )
    assert totals["total_runs"] == 7
    assert totals["no_balls"] == 1
    assert state["batters"]["IND_2"]["runs"] == 4
    assert state["batters"]["IND_2"]["fours"] == 1
    assert rnb["legal_ball_number"] == 1

    # Complete remaining 5 legal balls as dots -> over ends, strike rotates & bowler rotates
    initial_bowler = state["bowler_id"]
    for _ in range(5):
        res = apply_delivery(state, totals, DeliveryOutcome(runs_off_bat=0), bowl_team)

    assert res["over_completed"] is True
    assert res["overs_display"] == "1.0"
    assert state["striker_id"] == "IND_1"
    assert state["bowler_id"] != initial_bowler


def test_all_out_completes_innings():
    bat_team = _sample_squad("IND")
    bowl_team = _sample_squad("AUS")
    state = build_initial_innings_state(bat_team, bowl_team)
    totals = {
        "total_runs": 0,
        "wickets": 0,
        "legal_balls": 0,
        "extras_total": 0,
        "wides": 0,
        "no_balls": 0,
    }
    rng = random.Random(42)
    for idx in range(10):
        res = apply_delivery(
            state,
            totals,
            DeliveryOutcome(is_wicket=True, wicket_type="bowled"),
            bowl_team,
            rng=rng,
        )
        if idx < 9:
            assert res["innings_completed"] is False
        else:
            assert res["innings_completed"] is True
            assert totals["wickets"] == 10
            assert len(state["fall_of_wickets"]) == 10
