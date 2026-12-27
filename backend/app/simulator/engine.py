from dataclasses import dataclass
import random
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class DeliveryOutcome:
    runs_off_bat: int = 0
    extras: int = 0
    extra_type: Optional[str] = None  # "wide" | "noball" | None
    is_legal: bool = True
    is_wicket: bool = False
    wicket_type: Optional[str] = None

    @property
    def total_runs(self) -> int:
        return self.runs_off_bat + self.extras

    @property
    def is_four(self) -> bool:
        return self.runs_off_bat == 4

    @property
    def is_six(self) -> bool:
        return self.runs_off_bat == 6

    @property
    def event_label(self) -> str:
        if self.is_wicket:
            return "W"
        if self.extra_type == "wide":
            return f"{self.total_runs}Wd" if self.total_runs > 1 else "Wd"
        if self.extra_type == "noball":
            return f"{self.runs_off_bat}NB" if self.runs_off_bat > 0 else "NB"
        return str(self.runs_off_bat)


def format_overs(legal_balls: int) -> str:
    return f"{legal_balls // 6}.{legal_balls % 6}"


def calculate_crr(total_runs: int, legal_balls: int) -> float:
    if legal_balls <= 0:
        return 0.0
    return round((total_runs * 6.0) / legal_balls, 2)


def calculate_rrr(
    target_runs: Optional[int], total_runs: int, legal_balls: int, overs_per_innings: int
) -> Optional[float]:
    if target_runs is None:
        return None
    runs_needed = target_runs - total_runs
    if runs_needed <= 0:
        return 0.0
    remaining_balls = max(0, overs_per_innings * 6 - legal_balls)
    if remaining_balls <= 0:
        return None
    return round((runs_needed * 6.0) / remaining_balls, 2)


def sample_t20_outcome(
    rng: Optional[random.Random] = None,
    over_number: int = 1,
    wickets_down: int = 0,
) -> DeliveryOutcome:
    """Sample a realistic T20 delivery outcome using phase-aware weights."""
    r = rng or random
    # Slight phase adjustments: powerplay (1-6), middle (7-15), death (16-20)
    if over_number <= 6:
        weights = [
            ("dot", 32),
            ("1", 28),
            ("2", 9),
            ("3", 2),
            ("4", 15),
            ("6", 6),
            ("wicket", 4),
            ("wide", 3),
            ("noball", 1),
        ]
    elif over_number <= 15:
        weights = [
            ("dot", 30),
            ("1", 36),
            ("2", 10),
            ("3", 2),
            ("4", 10),
            ("6", 5),
            ("wicket", 4),
            ("wide", 2),
            ("noball", 1),
        ]
    else:
        # Death overs: higher boundaries and slightly higher wickets
        wicket_w = 7 if wickets_down < 8 else 5
        weights = [
            ("dot", 22),
            ("1", 28),
            ("2", 11),
            ("3", 2),
            ("4", 14),
            ("6", 12),
            ("wicket", wicket_w),
            ("wide", 3),
            ("noball", 1),
        ]

    labels = [w[0] for w in weights]
    probs = [w[1] for w in weights]
    choice = r.choices(labels, weights=probs, k=1)[0]

    if choice == "dot":
        return DeliveryOutcome(runs_off_bat=0)
    if choice == "1":
        return DeliveryOutcome(runs_off_bat=1)
    if choice == "2":
        return DeliveryOutcome(runs_off_bat=2)
    if choice == "3":
        return DeliveryOutcome(runs_off_bat=3)
    if choice == "4":
        return DeliveryOutcome(runs_off_bat=4)
    if choice == "6":
        return DeliveryOutcome(runs_off_bat=6)
    if choice == "wide":
        return DeliveryOutcome(runs_off_bat=0, extras=1, extra_type="wide", is_legal=False)
    if choice == "noball":
        bat_runs = r.choices([0, 1, 4, 6], weights=[55, 25, 13, 7], k=1)[0]
        return DeliveryOutcome(
            runs_off_bat=bat_runs, extras=1, extra_type="noball", is_legal=False
        )
    # Wicket
    wicket_type = r.choices(
        ["caught", "bowled", "lbw", "run_out", "stumped"],
        weights=[52, 22, 14, 8, 4],
        k=1,
    )[0]
    return DeliveryOutcome(runs_off_bat=0, is_legal=True, is_wicket=True, wicket_type=wicket_type)


def build_initial_innings_state(
    batting_players: List[Dict[str, Any]],
    bowling_players: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Initialize batting/bowling scorecard state for a new innings."""
    batting_order = [p["id"] for p in sorted(batting_players, key=lambda x: x["batting_order"])]
    bowlers = [
        p["id"]
        for p in sorted(bowling_players, key=lambda x: x["batting_order"], reverse=True)
        if p["role"] in ("bowler", "allrounder") or p.get("bowling_style")
    ]
    if len(bowlers) < 5:
        bowlers = [p["id"] for p in sorted(bowling_players, key=lambda x: x["batting_order"], reverse=True)[:5]]

    batters_stats: Dict[str, Dict[str, Any]] = {}
    for p in batting_players:
        batters_stats[p["id"]] = {
            "player_id": p["id"],
            "name": p["name"],
            "batting_order": p["batting_order"],
            "is_captain": p.get("is_captain", False),
            "is_keeper": p.get("is_keeper", False),
            "runs": 0,
            "balls": 0,
            "fours": 0,
            "sixes": 0,
            "did_bat": p["id"] in batting_order[:2],
            "is_out": False,
            "dismissal_text": "not out" if p["id"] in batting_order[:2] else "",
        }

    bowlers_stats: Dict[str, Dict[str, Any]] = {}
    for p in bowling_players:
        if p["id"] in bowlers:
            bowlers_stats[p["id"]] = {
                "player_id": p["id"],
                "name": p["name"],
                "bowling_style": p.get("bowling_style", ""),
                "legal_balls": 0,
                "maidens": 0,
                "runs": 0,
                "wickets": 0,
            }

    striker_id = batting_order[0]
    non_striker_id = batting_order[1]
    bowler_id = bowlers[0]

    return {
        "batting_order": batting_order,
        "bowling_rotation": bowlers,
        "next_batter_index": 2,
        "striker_id": striker_id,
        "non_striker_id": non_striker_id,
        "bowler_id": bowler_id,
        "over_ball_counter": 0,
        "current_over_runs": 0,
        "current_partnership": {
            "batter1_id": striker_id,
            "batter2_id": non_striker_id,
            "runs": 0,
            "balls": 0,
        },
        "partnerships": [],
        "fall_of_wickets": [],
        "batters": batters_stats,
        "bowlers": bowlers_stats,
        "overs_runs": {},
    }


def _select_next_bowler(
    innings_state: Dict[str, Any], current_bowler_id: str, overs_per_innings: int
) -> str:
    max_balls_per_bowler = max(6, (overs_per_innings // 5) * 6)
    bowlers = innings_state["bowlers"]
    candidates = [
        b
        for bid, b in bowlers.items()
        if bid != current_bowler_id and b["legal_balls"] < max_balls_per_bowler
    ]
    if not candidates:
        candidates = [b for bid, b in bowlers.items() if bid != current_bowler_id]
    if not candidates:
        return current_bowler_id
    candidates.sort(key=lambda b: (b["legal_balls"], b["runs"]))
    return candidates[0]["player_id"]


def _format_dismissal(
    wicket_type: str,
    bowler_name: str,
    bowling_players: List[Dict[str, Any]],
    rng: Optional[random.Random] = None,
) -> str:
    r = rng or random
    last_name = bowler_name.split()[-1]
    if wicket_type == "bowled":
        return f"b {last_name}"
    if wicket_type == "lbw":
        return f"lbw b {last_name}"
    if wicket_type == "stumped":
        keepers = [p for p in bowling_players if p.get("is_keeper")]
        keeper_name = (keepers[0]["name"] if keepers else bowling_players[0]["name"]).split()[-1]
        return f"st {keeper_name} b {last_name}"
    if wicket_type == "run_out":
        fielder = r.choice(bowling_players)["name"].split()[-1]
        return f"run out ({fielder})"
    # caught
    fielder = r.choice(bowling_players)["name"].split()[-1]
    if fielder == last_name:
        return f"c & b {last_name}"
    return f"c {fielder} b {last_name}"


def apply_delivery(
    innings_state: Dict[str, Any],
    innings_totals: Dict[str, Any],
    outcome: DeliveryOutcome,
    bowling_players: List[Dict[str, Any]],
    overs_per_innings: int = 20,
    target_runs: Optional[int] = None,
    rng: Optional[random.Random] = None,
) -> Dict[str, Any]:
    """
    Pure state transition applying one delivery to an innings.
    Mutates copies/dicts cleanly and returns delivery metadata + completion flags.
    """
    legal_balls_before = innings_totals["legal_balls"]
    over_number = (legal_balls_before // 6) + 1
    innings_state["over_ball_counter"] += 1
    ball_in_over = innings_state["over_ball_counter"]

    striker_id = innings_state["striker_id"]
    non_striker_id = innings_state["non_striker_id"]
    bowler_id = innings_state["bowler_id"]

    batter = innings_state["batters"][striker_id]
    bowler = innings_state["bowlers"][bowler_id]

    # Update runs and extras
    innings_totals["total_runs"] += outcome.total_runs
    innings_totals["extras_total"] += outcome.extras
    if outcome.extra_type == "wide":
        innings_totals["wides"] += outcome.extras
    elif outcome.extra_type == "noball":
        innings_totals["no_balls"] += outcome.extras

    # Update batter stats (wides do not count as balls faced)
    if outcome.extra_type != "wide":
        batter["balls"] += 1
    batter["runs"] += outcome.runs_off_bat
    if outcome.is_four:
        batter["fours"] += 1
    if outcome.is_six:
        batter["sixes"] += 1

    # Update bowler stats
    bowler["runs"] += outcome.total_runs
    if outcome.is_legal:
        bowler["legal_balls"] += 1
        innings_totals["legal_balls"] += 1

    innings_state["current_over_runs"] += outcome.total_runs
    over_key = str(over_number)
    innings_state["overs_runs"][over_key] = (
        innings_state["overs_runs"].get(over_key, 0) + outcome.total_runs
    )

    # Partnership update
    part = innings_state["current_partnership"]
    part["runs"] += outcome.total_runs
    if outcome.extra_type != "wide":
        part["balls"] += 1

    overs_disp = format_overs(innings_totals["legal_balls"])

    dismissed_player_id: Optional[str] = None
    dismissal_text: Optional[str] = None
    if outcome.is_wicket:
        innings_totals["wickets"] += 1
        dismissed_player_id = striker_id
        dismissal_text = _format_dismissal(
            outcome.wicket_type or "caught", bowler["name"], bowling_players, rng=rng
        )
        batter["is_out"] = True
        batter["dismissal_text"] = dismissal_text
        if outcome.wicket_type != "run_out":
            bowler["wickets"] += 1

        innings_state["fall_of_wickets"].append(
            {
                "wicket_number": innings_totals["wickets"],
                "score_runs": innings_totals["total_runs"],
                "overs_display": overs_disp,
                "player_id": striker_id,
                "player_name": batter["name"],
                "dismissal_text": dismissal_text,
            }
        )
        innings_state["partnerships"].append(
            {
                "batter1_id": part["batter1_id"],
                "batter1_name": innings_state["batters"][part["batter1_id"]]["name"],
                "batter2_id": part["batter2_id"],
                "batter2_name": innings_state["batters"][part["batter2_id"]]["name"],
                "runs": part["runs"],
                "balls": part["balls"],
                "wicket_number": innings_totals["wickets"],
            }
        )

        # Bring in next batter if wickets < 10
        if innings_totals["wickets"] < 10:
            next_idx = innings_state["next_batter_index"]
            next_batter_id = innings_state["batting_order"][next_idx]
            innings_state["next_batter_index"] = next_idx + 1
            innings_state["striker_id"] = next_batter_id
            innings_state["batters"][next_batter_id]["did_bat"] = True
            innings_state["batters"][next_batter_id]["dismissal_text"] = "not out"
            innings_state["current_partnership"] = {
                "batter1_id": next_batter_id,
                "batter2_id": non_striker_id,
                "runs": 0,
                "balls": 0,
            }

    # Check innings completion
    max_legal_balls = overs_per_innings * 6
    target_chased = target_runs is not None and innings_totals["total_runs"] >= target_runs
    all_out = innings_totals["wickets"] >= 10
    overs_finished = innings_totals["legal_balls"] >= max_legal_balls
    innings_completed = target_chased or all_out or overs_finished

    over_completed = outcome.is_legal and (innings_totals["legal_balls"] % 6 == 0)

    # Strike rotation on odd runs off bat (if not wicket)
    if not outcome.is_wicket and (outcome.runs_off_bat % 2 == 1):
        innings_state["striker_id"], innings_state["non_striker_id"] = (
            innings_state["non_striker_id"],
            innings_state["striker_id"],
        )

    # End-of-over handling
    if over_completed:
        if innings_state["current_over_runs"] == 0:
            bowler["maidens"] += 1
        innings_state["over_ball_counter"] = 0
        innings_state["current_over_runs"] = 0
        if not innings_completed:
            innings_state["striker_id"], innings_state["non_striker_id"] = (
                innings_state["non_striker_id"],
                innings_state["striker_id"],
            )
            innings_state["bowler_id"] = _select_next_bowler(
                innings_state, bowler_id, overs_per_innings
            )

    if innings_completed and not outcome.is_wicket:
        # Record unbeaten final partnership
        final_part = innings_state["current_partnership"]
        if final_part["balls"] > 0 or final_part["runs"] > 0:
            innings_state["partnerships"].append(
                {
                    "batter1_id": final_part["batter1_id"],
                    "batter1_name": innings_state["batters"][final_part["batter1_id"]]["name"],
                    "batter2_id": final_part["batter2_id"],
                    "batter2_name": innings_state["batters"][final_part["batter2_id"]]["name"],
                    "runs": final_part["runs"],
                    "balls": final_part["balls"],
                    "wicket_number": None,
                }
            )

    return {
        "over_number": over_number,
        "ball_in_over": ball_in_over,
        "legal_ball_number": innings_totals["legal_balls"],
        "batter_id": striker_id,
        "non_striker_id": non_striker_id,
        "bowler_id": bowler_id,
        "dismissed_player_id": dismissed_player_id,
        "dismissal_text": dismissal_text,
        "score_runs": innings_totals["total_runs"],
        "score_wickets": innings_totals["wickets"],
        "overs_display": overs_disp,
        "over_completed": over_completed,
        "over_runs": innings_state["overs_runs"].get(over_key, 0),
        "innings_completed": innings_completed,
        "target_chased": target_chased,
    }
