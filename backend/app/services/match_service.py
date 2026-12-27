import asyncio
from copy import deepcopy
import logging
import random
from typing import Any, Awaitable, Callable, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.models.commentary import Commentary
from app.models.match import Ball, Innings, InningsSummary, Match, Player, Team
from app.schemas.match import (
    BallOut,
    BatterStatOut,
    BowlerStatOut,
    FallOfWicketOut,
    InningsScorecardOut,
    InningsSummaryOut,
    MatchDetailOut,
    MatchSummaryOut,
    PartnershipOut,
    TeamOut,
)
from app.services.pubsub import event_bus
from app.simulator.engine import (
    DeliveryOutcome,
    apply_delivery,
    build_initial_innings_state,
    calculate_crr,
    calculate_rrr,
    format_overs,
    sample_t20_outcome,
)
from app.simulator.seed import ensure_demo_match

logger = logging.getLogger(__name__)

_match_locks: Dict[str, asyncio.Lock] = {}


def get_match_lock(match_id: str) -> asyncio.Lock:
    lock = _match_locks.get(match_id)
    if lock is None:
        lock = asyncio.Lock()
        _match_locks[match_id] = lock
    return lock


OverCompletedHook = Callable[[AsyncSession, str, int, int, int, int], Awaitable[Optional[Dict[str, Any]]]]
BallAsyncHook = Callable[[Dict[str, Any]], Awaitable[None]]
InningsCompletedHook = Callable[[str, int, int], Awaitable[None]]


class MatchHookRegistry:
    on_over_completed: Optional[OverCompletedHook] = None
    on_ball_async: Optional[BallAsyncHook] = None
    on_innings_completed: Optional[InningsCompletedHook] = None


match_hooks = MatchHookRegistry()


def build_template_commentary(
    batter_name: str,
    bowler_name: str,
    outcome: DeliveryOutcome,
    overs_display: str,
    score_runs: int,
    score_wickets: int,
    dismissal_text: Optional[str] = None,
) -> str:
    if outcome.is_wicket:
        return (
            f"{overs_display}: WICKET! {bowler_name} strikes — {batter_name} is out "
            f"({dismissal_text or outcome.wicket_type}). Score {score_runs}/{score_wickets}."
        )
    if outcome.extra_type == "wide":
        return f"{overs_display}: Wide down the leg side by {bowler_name}, {outcome.total_runs} extra run."
    if outcome.extra_type == "noball":
        if outcome.runs_off_bat > 0:
            return (
                f"{overs_display}: No-ball by {bowler_name}! {batter_name} takes {outcome.runs_off_bat} "
                f"off the bat for {outcome.total_runs} total runs."
            )
        return f"{overs_display}: Overstepped! No-ball called against {bowler_name}."
    if outcome.is_six:
        return f"{overs_display}: SIX! {batter_name} launches {bowler_name} high over the ropes!"
    if outcome.is_four:
        return f"{overs_display}: FOUR! Crisp boundary by {batter_name} off {bowler_name}."
    if outcome.runs_off_bat == 0:
        return f"{overs_display}: Dot ball. Tight line from {bowler_name} to {batter_name}."
    run_word = "run" if outcome.runs_off_bat == 1 else "runs"
    return f"{overs_display}: {batter_name} works {bowler_name} for {outcome.runs_off_bat} {run_word}."


def _ball_to_out(
    ball: Ball,
    players_by_id: Dict[str, str],
) -> BallOut:
    commentary_text = ball.commentary.text if ball.commentary else None
    commentary_source = ball.commentary.source if ball.commentary else None
    return BallOut(
        id=ball.id,
        match_id=ball.match_id,
        game_cycle=ball.game_cycle,
        seq=ball.seq,
        innings=ball.innings_number,
        over=ball.over_number,
        ball_in_over=ball.ball_in_over,
        legal_ball_number=ball.legal_ball_number,
        batter_id=ball.batter_id,
        batter_name=players_by_id.get(ball.batter_id, "Batter"),
        non_striker_id=ball.non_striker_id,
        non_striker_name=players_by_id.get(ball.non_striker_id, "Non-Striker"),
        bowler_id=ball.bowler_id,
        bowler_name=players_by_id.get(ball.bowler_id, "Bowler"),
        runs_off_bat=ball.runs_off_bat,
        extras=ball.extras,
        extra_type=ball.extra_type,
        total_runs=ball.total_runs,
        is_legal=ball.is_legal,
        is_four=ball.is_four,
        is_six=ball.is_six,
        is_wicket=ball.is_wicket,
        wicket_type=ball.wicket_type,
        dismissed_player_id=ball.dismissed_player_id,
        dismissed_player_name=(
            players_by_id.get(ball.dismissed_player_id)
            if ball.dismissed_player_id
            else None
        ),
        score_runs=ball.score_runs,
        score_wickets=ball.score_wickets,
        overs_display=ball.overs_display,
        event_label=ball.event_label,
        commentary=commentary_text,
        commentary_source=commentary_source,
        created_at=ball.created_at,
    )


def ball_out_to_ws_event(
    ball_out: BallOut,
    match_status: str,
    target_runs: Optional[int],
    crr: float,
    rrr: Optional[float],
    remaining_balls: int,
    batting_team_short: str,
    bowling_team_short: str,
) -> Dict[str, Any]:
    data = ball_out.model_dump(mode="json")
    return {
        "type": "ball",
        "seq": ball_out.seq,
        "match_status": match_status,
        "target_runs": target_runs,
        "crr": crr,
        "rrr": rrr,
        "remaining_balls": remaining_balls,
        "batting_team": batting_team_short,
        "bowling_team": bowling_team_short,
        **data,
    }


async def _load_teams_and_players(
    session: AsyncSession, match: Match
) -> tuple[Dict[str, Team], Dict[str, str]]:
    teams = (
        await session.scalars(
            select(Team).where(Team.id.in_([match.team1_id, match.team2_id]))
        )
    ).all()
    team_map = {t.id: t for t in teams}
    players = (
        await session.scalars(
            select(Player).where(Player.team_id.in_([match.team1_id, match.team2_id]))
        )
    ).all()
    player_names = {p.id: p.name for p in players}
    return team_map, player_names


async def load_match_broadcast_meta(
    session: AsyncSession, match: Match
) -> Dict[str, Any]:
    team_map, _ = await _load_teams_and_players(session, match)
    active_innings = await session.scalar(
        select(Innings).where(
            Innings.match_id == match.id,
            Innings.game_cycle == match.game_cycle,
            Innings.innings_number == match.current_innings,
        )
    )
    total_runs = active_innings.total_runs if active_innings else 0
    legal_balls = active_innings.legal_balls if active_innings else 0
    batting_short = (
        team_map[match.batting_team_id].short_name
        if match.batting_team_id and match.batting_team_id in team_map
        else ""
    )
    bowling_short = (
        team_map[match.bowling_team_id].short_name
        if match.bowling_team_id and match.bowling_team_id in team_map
        else ""
    )
    return {
        "status": match.status,
        "target_runs": match.target_runs,
        "crr": calculate_crr(total_runs, legal_balls),
        "rrr": calculate_rrr(
            match.target_runs if match.current_innings == 2 else None,
            total_runs,
            legal_balls,
            match.overs_per_innings,
        ),
        "remaining_balls": max(0, match.overs_per_innings * 6 - legal_balls),
        "batting_team_short": batting_short,
        "bowling_team_short": bowling_short,
    }


async def get_balls_since(
    session: AsyncSession, match_id: str, since: int = 0, limit: int = 500
) -> List[BallOut]:
    match = await session.scalar(select(Match).where(Match.id == match_id))
    if match is None:
        raise NotFoundError(f"Match '{match_id}' not found")

    _, player_names = await _load_teams_and_players(session, match)
    stmt = (
        select(Ball)
        .where(Ball.match_id == match_id, Ball.seq > since)
        .order_by(Ball.seq.asc())
        .limit(limit)
    )
    balls = (await session.scalars(stmt)).all()
    return [_ball_to_out(b, player_names) for b in balls]


async def list_matches_summary(session: AsyncSession) -> List[MatchSummaryOut]:
    matches = (await session.scalars(select(Match).order_by(Match.created_at.asc()))).all()
    results: List[MatchSummaryOut] = []
    for match in matches:
        results.append(await build_match_summary(session, match))
    return results


async def build_match_summary(session: AsyncSession, match: Match) -> MatchSummaryOut:
    team_map, _ = await _load_teams_and_players(session, match)
    active_innings = await session.scalar(
        select(Innings).where(
            Innings.match_id == match.id,
            Innings.game_cycle == match.game_cycle,
            Innings.innings_number == match.current_innings,
        )
    )
    total_runs = active_innings.total_runs if active_innings else 0
    wickets = active_innings.wickets if active_innings else 0
    legal_balls = active_innings.legal_balls if active_innings else 0
    remaining = max(0, match.overs_per_innings * 6 - legal_balls)

    return MatchSummaryOut(
        id=match.id,
        title=match.title,
        format=match.format,
        venue=match.venue,
        status=match.status,
        game_cycle=match.game_cycle,
        last_seq=match.last_seq,
        current_innings=match.current_innings,
        overs_per_innings=match.overs_per_innings,
        target_runs=match.target_runs,
        result_text=match.result_text,
        team1=TeamOut.model_validate(team_map[match.team1_id]),
        team2=TeamOut.model_validate(team_map[match.team2_id]),
        batting_team=(
            TeamOut.model_validate(team_map[match.batting_team_id])
            if match.batting_team_id and match.batting_team_id in team_map
            else None
        ),
        bowling_team=(
            TeamOut.model_validate(team_map[match.bowling_team_id])
            if match.bowling_team_id and match.bowling_team_id in team_map
            else None
        ),
        score_runs=total_runs,
        score_wickets=wickets,
        overs_display=format_overs(legal_balls),
        crr=calculate_crr(total_runs, legal_balls),
        rrr=calculate_rrr(
            match.target_runs, total_runs, legal_balls, match.overs_per_innings
        ),
        remaining_balls=remaining,
    )


def _to_batter_stat(raw: Dict[str, Any]) -> BatterStatOut:
    balls = raw["balls"]
    runs = raw["runs"]
    sr = round((runs * 100.0) / balls, 2) if balls > 0 else 0.0
    return BatterStatOut(
        player_id=raw["player_id"],
        name=raw["name"],
        batting_order=raw["batting_order"],
        is_captain=raw.get("is_captain", False),
        is_keeper=raw.get("is_keeper", False),
        runs=runs,
        balls=balls,
        fours=raw["fours"],
        sixes=raw["sixes"],
        strike_rate=sr,
        did_bat=raw.get("did_bat", False),
        is_out=raw.get("is_out", False),
        dismissal_text=raw.get("dismissal_text", ""),
    )


def _to_bowler_stat(raw: Dict[str, Any]) -> BowlerStatOut:
    lb = raw["legal_balls"]
    runs = raw["runs"]
    econ = round((runs * 6.0) / lb, 2) if lb > 0 else 0.0
    return BowlerStatOut(
        player_id=raw["player_id"],
        name=raw["name"],
        bowling_style=raw.get("bowling_style", ""),
        overs_display=format_overs(lb),
        legal_balls=lb,
        maidens=raw["maidens"],
        runs=runs,
        wickets=raw["wickets"],
        economy=econ,
    )


async def get_match_detail(session: AsyncSession, match_id: str) -> MatchDetailOut:
    match = await session.scalar(select(Match).where(Match.id == match_id))
    if match is None:
        raise NotFoundError(f"Match '{match_id}' not found")

    team_map, player_names = await _load_teams_and_players(session, match)
    summary = await build_match_summary(session, match)

    innings_rows = (
        await session.scalars(
            select(Innings)
            .where(Innings.match_id == match.id, Innings.game_cycle == match.game_cycle)
            .order_by(Innings.innings_number.asc())
        )
    ).all()

    state_innings = (match.state_json or {}).get("innings", {})
    scorecards: List[InningsScorecardOut] = []
    striker_out: Optional[BatterStatOut] = None
    non_striker_out: Optional[BatterStatOut] = None
    bowler_out: Optional[BowlerStatOut] = None
    current_part_out: Optional[PartnershipOut] = None
    current_over_number = 1

    for inn in innings_rows:
        inn_state = state_innings.get(str(inn.innings_number), {})
        batters_dict = inn_state.get("batters", {})
        bowlers_dict = inn_state.get("bowlers", {})

        batters_list = sorted(
            [_to_batter_stat(v) for v in batters_dict.values()],
            key=lambda b: b.batting_order,
        )
        bowlers_list = [_to_bowler_stat(v) for v in bowlers_dict.values() if v["legal_balls"] > 0 or v["runs"] > 0]
        if not bowlers_list:
            bowlers_list = [_to_bowler_stat(v) for v in bowlers_dict.values()]

        scorecards.append(
            InningsScorecardOut(
                innings_number=inn.innings_number,
                batting_team=TeamOut.model_validate(team_map[inn.batting_team_id]),
                bowling_team=TeamOut.model_validate(team_map[inn.bowling_team_id]),
                total_runs=inn.total_runs,
                wickets=inn.wickets,
                legal_balls=inn.legal_balls,
                overs_display=format_overs(inn.legal_balls),
                crr=calculate_crr(inn.total_runs, inn.legal_balls),
                extras_total=inn.extras_total,
                wides=inn.wides,
                no_balls=inn.no_balls,
                is_completed=inn.is_completed,
                target_runs=inn.target_runs,
                batters=batters_list,
                bowlers=bowlers_list,
                fall_of_wickets=[
                    FallOfWicketOut(**f) for f in inn_state.get("fall_of_wickets", [])
                ],
                partnerships=[
                    PartnershipOut(**p) for p in inn_state.get("partnerships", [])
                ],
                overs_runs=inn_state.get("overs_runs", {}),
            )
        )

        if inn.innings_number == match.current_innings:
            current_over_number = min(
                match.overs_per_innings, (inn.legal_balls // 6) + 1
            )
            sid = inn_state.get("striker_id")
            nsid = inn_state.get("non_striker_id")
            bid = inn_state.get("bowler_id")
            if sid and sid in batters_dict:
                striker_out = _to_batter_stat(batters_dict[sid])
            if nsid and nsid in batters_dict:
                non_striker_out = _to_batter_stat(batters_dict[nsid])
            if bid and bid in bowlers_dict:
                bowler_out = _to_bowler_stat(bowlers_dict[bid])
            cp = inn_state.get("current_partnership")
            if cp:
                b1 = batters_dict.get(cp["batter1_id"], {})
                b2 = batters_dict.get(cp["batter2_id"], {})
                current_part_out = PartnershipOut(
                    batter1_id=cp["batter1_id"],
                    batter1_name=b1.get("name", "Batter 1"),
                    batter2_id=cp["batter2_id"],
                    batter2_name=b2.get("name", "Batter 2"),
                    runs=cp["runs"],
                    balls=cp["balls"],
                )

    recent_balls_rows = (
        await session.scalars(
            select(Ball)
            .where(Ball.match_id == match.id, Ball.game_cycle == match.game_cycle)
            .order_by(Ball.seq.desc())
            .limit(30)
        )
    ).all()
    recent_balls = [_ball_to_out(b, player_names) for b in reversed(recent_balls_rows)]

    summaries_rows = (
        await session.scalars(
            select(InningsSummary)
            .where(
                InningsSummary.match_id == match.id,
                InningsSummary.game_cycle == match.game_cycle,
            )
            .order_by(InningsSummary.innings_number.asc())
        )
    ).all()
    summaries = [
        InningsSummaryOut(
            innings_number=s.innings_number,
            game_cycle=s.game_cycle,
            summary_text=s.summary_text,
            highlights=list(s.highlights_json or []),
            source=s.source,
            created_at=s.created_at,
        )
        for s in summaries_rows
    ]

    return MatchDetailOut(
        **summary.model_dump(),
        toss_winner_id=match.toss_winner_id,
        toss_decision=match.toss_decision,
        winner_team_id=match.winner_team_id,
        current_over_number=current_over_number,
        striker=striker_out,
        non_striker=non_striker_out,
        current_bowler=bowler_out,
        current_partnership=current_part_out,
        recent_balls=recent_balls,
        innings_scorecards=scorecards,
        innings_summaries=summaries,
    )


async def step_match_delivery(
    session: AsyncSession,
    match_id: str,
    outcome: Optional[DeliveryOutcome] = None,
    rng: Optional[random.Random] = None,
    broadcast: bool = True,
) -> Dict[str, Any]:
    """
    Advance the cricket match by one delivery atomically.
    Persists Ball + Match + Innings BEFORE broadcasting via EventBus.
    """
    settings = get_settings()
    events_to_publish: List[Dict[str, Any]] = []
    async_ball_context: Optional[Dict[str, Any]] = None
    completed_innings_num: Optional[int] = None
    cycle_for_hooks: int = 1

    async with get_match_lock(match_id):
        stmt = select(Match).where(Match.id == match_id)
        if settings.is_postgres:
            stmt = stmt.with_for_update()
        match = await session.scalar(stmt)
        if match is None:
            if match_id == settings.simulator_match_id:
                match = await ensure_demo_match(session, match_id=match_id)
            else:
                raise NotFoundError(f"Match '{match_id}' not found")

        team_map, player_names = await _load_teams_and_players(session, match)
        state = deepcopy(match.state_json or {})
        players_by_team = state.get("players_by_team", {})

        # Automatic restart if match is completed (last_seq NEVER resets!)
        if match.status == "completed":
            new_cycle = match.game_cycle + 1
            if new_cycle % 2 == 1:
                bat_first_id, bowl_first_id = match.team1_id, match.team2_id
            else:
                bat_first_id, bowl_first_id = match.team2_id, match.team1_id

            innings1_state = build_initial_innings_state(
                players_by_team[bat_first_id], players_by_team[bowl_first_id]
            )
            match.game_cycle = new_cycle
            match.current_innings = 1
            match.batting_team_id = bat_first_id
            match.bowling_team_id = bowl_first_id
            match.toss_winner_id = bat_first_id
            match.toss_decision = "bat"
            match.target_runs = None
            match.winner_team_id = None
            match.result_text = None
            match.status = "live"
            state["innings"] = {"1": innings1_state}
            match.state_json = state
            flag_modified(match, "state_json")

            new_inn = Innings(
                match_id=match.id,
                game_cycle=new_cycle,
                innings_number=1,
                batting_team_id=bat_first_id,
                bowling_team_id=bowl_first_id,
            )
            session.add(new_inn)
            await session.flush()

            events_to_publish.append(
                {
                    "type": "match_restart",
                    "match_id": match.id,
                    "game_cycle": new_cycle,
                    "last_seq": match.last_seq,
                    "batting_team": team_map[bat_first_id].short_name,
                    "bowling_team": team_map[bowl_first_id].short_name,
                }
            )

        cycle_for_hooks = match.game_cycle
        inn_num = match.current_innings
        innings_row = await session.scalar(
            select(Innings).where(
                Innings.match_id == match.id,
                Innings.game_cycle == match.game_cycle,
                Innings.innings_number == inn_num,
            )
        )
        if innings_row is None:
            raise NotFoundError(f"Active innings not found for match '{match_id}'")

        inn_state = state["innings"][str(inn_num)]
        bowling_players = players_by_team[innings_row.bowling_team_id]

        innings_totals = {
            "total_runs": innings_row.total_runs,
            "wickets": innings_row.wickets,
            "legal_balls": innings_row.legal_balls,
            "extras_total": innings_row.extras_total,
            "wides": innings_row.wides,
            "no_balls": innings_row.no_balls,
        }

        over_before = (innings_totals["legal_balls"] // 6) + 1
        chosen_outcome = outcome or sample_t20_outcome(
            rng=rng,
            over_number=over_before,
            wickets_down=innings_totals["wickets"],
        )

        transition = apply_delivery(
            innings_state=inn_state,
            innings_totals=innings_totals,
            outcome=chosen_outcome,
            bowling_players=bowling_players,
            overs_per_innings=match.overs_per_innings,
            target_runs=match.target_runs,
            rng=rng,
        )

        match.last_seq += 1
        seq = match.last_seq

        innings_row.total_runs = innings_totals["total_runs"]
        innings_row.wickets = innings_totals["wickets"]
        innings_row.legal_balls = innings_totals["legal_balls"]
        innings_row.extras_total = innings_totals["extras_total"]
        innings_row.wides = innings_totals["wides"]
        innings_row.no_balls = innings_totals["no_balls"]

        batter_name = player_names.get(transition["batter_id"], "Batter")
        bowler_name = player_names.get(transition["bowler_id"], "Bowler")

        template_text = build_template_commentary(
            batter_name=batter_name,
            bowler_name=bowler_name,
            outcome=chosen_outcome,
            overs_display=transition["overs_display"],
            score_runs=transition["score_runs"],
            score_wickets=transition["score_wickets"],
            dismissal_text=transition["dismissal_text"],
        )

        ball = Ball(
            match_id=match.id,
            innings_id=innings_row.id,
            game_cycle=match.game_cycle,
            seq=seq,
            innings_number=inn_num,
            over_number=transition["over_number"],
            ball_in_over=transition["ball_in_over"],
            legal_ball_number=transition["legal_ball_number"],
            batter_id=transition["batter_id"],
            non_striker_id=transition["non_striker_id"],
            bowler_id=transition["bowler_id"],
            runs_off_bat=chosen_outcome.runs_off_bat,
            extras=chosen_outcome.extras,
            extra_type=chosen_outcome.extra_type,
            total_runs=chosen_outcome.total_runs,
            is_legal=chosen_outcome.is_legal,
            is_four=chosen_outcome.is_four,
            is_six=chosen_outcome.is_six,
            is_wicket=chosen_outcome.is_wicket,
            wicket_type=chosen_outcome.wicket_type,
            dismissed_player_id=transition["dismissed_player_id"],
            score_runs=transition["score_runs"],
            score_wickets=transition["score_wickets"],
            overs_display=transition["overs_display"],
            event_label=chosen_outcome.event_label,
        )
        session.add(ball)
        await session.flush()

        commentary_row = Commentary(
            match_id=match.id,
            ball_id=ball.id,
            seq=seq,
            game_cycle=match.game_cycle,
            text=template_text,
            source="template",
        )
        session.add(commentary_row)
        await session.flush()
        ball.commentary = commentary_row

        # Handle innings / match completion transitions
        leaderboard_event: Optional[Dict[str, Any]] = None
        if (transition["over_completed"] or transition["innings_completed"]) and match_hooks.on_over_completed is not None:
            leaderboard_event = await match_hooks.on_over_completed(
                session,
                match.id,
                match.game_cycle,
                inn_num,
                transition["over_number"],
                transition["over_runs"],
            )

        batting_team = team_map[innings_row.batting_team_id]
        bowling_team = team_map[innings_row.bowling_team_id]

        if transition["innings_completed"]:
            innings_row.is_completed = True
            completed_innings_num = inn_num
            if inn_num == 1:
                target = innings_row.total_runs + 1
                match.target_runs = target
                match.current_innings = 2
                match.batting_team_id = bowling_team.id
                match.bowling_team_id = batting_team.id

                innings2_state = build_initial_innings_state(
                    players_by_team[bowling_team.id], players_by_team[batting_team.id]
                )
                state["innings"]["2"] = innings2_state
                innings2 = Innings(
                    match_id=match.id,
                    game_cycle=match.game_cycle,
                    innings_number=2,
                    batting_team_id=bowling_team.id,
                    bowling_team_id=batting_team.id,
                    target_runs=target,
                )
                session.add(innings2)

                events_to_publish.append(
                    {
                        "type": "innings_end",
                        "match_id": match.id,
                        "game_cycle": match.game_cycle,
                        "innings": 1,
                        "total_runs": innings_row.total_runs,
                        "wickets": innings_row.wickets,
                        "overs_display": transition["overs_display"],
                        "target_runs": target,
                        "batting_team": batting_team.short_name,
                    }
                )
            else:
                # Match completed
                target = match.target_runs or 1
                if innings_row.total_runs >= target:
                    wickets_left = 10 - innings_row.wickets
                    match.winner_team_id = batting_team.id
                    match.result_text = (
                        f"{batting_team.name} won by {wickets_left} "
                        f"wicket{'s' if wickets_left != 1 else ''}"
                    )
                elif innings_row.total_runs == target - 1:
                    match.winner_team_id = None
                    match.result_text = "Match Tied!"
                else:
                    margin = (target - 1) - innings_row.total_runs
                    match.winner_team_id = bowling_team.id
                    match.result_text = (
                        f"{bowling_team.name} won by {margin} "
                        f"run{'s' if margin != 1 else ''}"
                    )
                match.status = "completed"
                events_to_publish.append(
                    {
                        "type": "innings_end",
                        "match_id": match.id,
                        "game_cycle": match.game_cycle,
                        "innings": 2,
                        "total_runs": innings_row.total_runs,
                        "wickets": innings_row.wickets,
                        "overs_display": transition["overs_display"],
                        "target_runs": match.target_runs,
                        "batting_team": batting_team.short_name,
                    }
                )
                events_to_publish.append(
                    {
                        "type": "match_end",
                        "match_id": match.id,
                        "game_cycle": match.game_cycle,
                        "winner_team_id": match.winner_team_id,
                        "result_text": match.result_text,
                        "seq": seq,
                    }
                )

        match.state_json = state
        flag_modified(match, "state_json")

        await session.commit()
        await session.refresh(ball)

        ball_out = _ball_to_out(ball, player_names)
        crr = calculate_crr(innings_row.total_runs, innings_row.legal_balls)
        rrr = calculate_rrr(
            match.target_runs if inn_num == 2 else None,
            innings_row.total_runs,
            innings_row.legal_balls,
            match.overs_per_innings,
        )
        remaining_balls = max(0, match.overs_per_innings * 6 - innings_row.legal_balls)

        ball_event = ball_out_to_ws_event(
            ball_out=ball_out,
            match_status=match.status,
            target_runs=match.target_runs,
            crr=crr,
            rrr=rrr,
            remaining_balls=remaining_balls,
            batting_team_short=batting_team.short_name,
            bowling_team_short=bowling_team.short_name,
        )

        # Put ball_event right after match_restart (if restarted) and before innings_end/match_end
        if events_to_publish and events_to_publish[0]["type"] == "match_restart":
            events_to_publish.insert(1, ball_event)
        else:
            events_to_publish.insert(0, ball_event)

        if leaderboard_event is not None:
            events_to_publish.append(leaderboard_event)

        async_ball_context = {
            "match_id": match.id,
            "ball_id": ball.id,
            "seq": seq,
            "game_cycle": match.game_cycle,
            "innings": inn_num,
            "over": transition["over_number"],
            "ball_in_over": transition["ball_in_over"],
            "overs_display": transition["overs_display"],
            "batter_name": batter_name,
            "bowler_name": bowler_name,
            "batting_team": batting_team.name,
            "bowling_team": bowling_team.name,
            "runs_off_bat": chosen_outcome.runs_off_bat,
            "extras": chosen_outcome.extras,
            "extra_type": chosen_outcome.extra_type,
            "total_runs": chosen_outcome.total_runs,
            "is_four": chosen_outcome.is_four,
            "is_six": chosen_outcome.is_six,
            "is_wicket": chosen_outcome.is_wicket,
            "wicket_type": chosen_outcome.wicket_type,
            "dismissal_text": transition["dismissal_text"],
            "score_runs": transition["score_runs"],
            "score_wickets": transition["score_wickets"],
            "event_label": chosen_outcome.event_label,
        }

    # Publish AFTER releasing DB transaction & match lock
    if broadcast:
        for ev in events_to_publish:
            await event_bus.publish(match_id, ev)

        if async_ball_context and match_hooks.on_ball_async is not None:
            asyncio.create_task(match_hooks.on_ball_async(async_ball_context))

        if completed_innings_num is not None and match_hooks.on_innings_completed is not None:
            asyncio.create_task(
                match_hooks.on_innings_completed(
                    match_id, cycle_for_hooks, completed_innings_num
                )
            )

    return {
        "ball": ball_out,
        "events": events_to_publish,
        "context": async_ball_context,
    }
