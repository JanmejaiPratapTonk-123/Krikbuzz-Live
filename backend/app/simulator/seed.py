from typing import Any, Dict, List, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.match import Innings, Match, Player, Team
from app.simulator.engine import build_initial_innings_state

INDIA_SQUAD: List[Dict[str, Any]] = [
    {"name": "Rohit Sharma", "role": "batter", "batting_order": 1, "batting_style": "Right-hand bat", "bowling_style": "", "is_captain": True, "is_keeper": False},
    {"name": "Yashasvi Jaiswal", "role": "batter", "batting_order": 2, "batting_style": "Left-hand bat", "bowling_style": "", "is_captain": False, "is_keeper": False},
    {"name": "Virat Kohli", "role": "batter", "batting_order": 3, "batting_style": "Right-hand bat", "bowling_style": "", "is_captain": False, "is_keeper": False},
    {"name": "Suryakumar Yadav", "role": "batter", "batting_order": 4, "batting_style": "Right-hand bat", "bowling_style": "", "is_captain": False, "is_keeper": False},
    {"name": "Rishabh Pant", "role": "keeper", "batting_order": 5, "batting_style": "Left-hand bat", "bowling_style": "", "is_captain": False, "is_keeper": True},
    {"name": "Hardik Pandya", "role": "allrounder", "batting_order": 6, "batting_style": "Right-hand bat", "bowling_style": "Right-arm fast-medium", "is_captain": False, "is_keeper": False},
    {"name": "Ravindra Jadeja", "role": "allrounder", "batting_order": 7, "batting_style": "Left-hand bat", "bowling_style": "Slow left-arm orthodox", "is_captain": False, "is_keeper": False},
    {"name": "Axar Patel", "role": "allrounder", "batting_order": 8, "batting_style": "Left-hand bat", "bowling_style": "Slow left-arm orthodox", "is_captain": False, "is_keeper": False},
    {"name": "Kuldeep Yadav", "role": "bowler", "batting_order": 9, "batting_style": "Left-hand bat", "bowling_style": "Left-arm wrist-spin", "is_captain": False, "is_keeper": False},
    {"name": "Arshdeep Singh", "role": "bowler", "batting_order": 10, "batting_style": "Left-hand bat", "bowling_style": "Left-arm fast-medium", "is_captain": False, "is_keeper": False},
    {"name": "Jasprit Bumrah", "role": "bowler", "batting_order": 11, "batting_style": "Right-hand bat", "bowling_style": "Right-arm fast", "is_captain": False, "is_keeper": False},
]

AUSTRALIA_SQUAD: List[Dict[str, Any]] = [
    {"name": "Travis Head", "role": "batter", "batting_order": 1, "batting_style": "Left-hand bat", "bowling_style": "", "is_captain": False, "is_keeper": False},
    {"name": "Mitchell Marsh", "role": "allrounder", "batting_order": 2, "batting_style": "Right-hand bat", "bowling_style": "Right-arm medium", "is_captain": True, "is_keeper": False},
    {"name": "Glenn Maxwell", "role": "allrounder", "batting_order": 3, "batting_style": "Right-hand bat", "bowling_style": "Right-arm offbreak", "is_captain": False, "is_keeper": False},
    {"name": "Marcus Stoinis", "role": "allrounder", "batting_order": 4, "batting_style": "Right-hand bat", "bowling_style": "Right-arm medium", "is_captain": False, "is_keeper": False},
    {"name": "Tim David", "role": "batter", "batting_order": 5, "batting_style": "Right-hand bat", "bowling_style": "", "is_captain": False, "is_keeper": False},
    {"name": "Josh Inglis", "role": "keeper", "batting_order": 6, "batting_style": "Right-hand bat", "bowling_style": "", "is_captain": False, "is_keeper": True},
    {"name": "Pat Cummins", "role": "bowler", "batting_order": 7, "batting_style": "Right-hand bat", "bowling_style": "Right-arm fast", "is_captain": False, "is_keeper": False},
    {"name": "Mitchell Starc", "role": "bowler", "batting_order": 8, "batting_style": "Left-hand bat", "bowling_style": "Left-arm fast", "is_captain": False, "is_keeper": False},
    {"name": "Adam Zampa", "role": "bowler", "batting_order": 9, "batting_style": "Right-hand bat", "bowling_style": "Legbreak googly", "is_captain": False, "is_keeper": False},
    {"name": "Nathan Ellis", "role": "bowler", "batting_order": 10, "batting_style": "Right-hand bat", "bowling_style": "Right-arm fast-medium", "is_captain": False, "is_keeper": False},
    {"name": "Josh Hazlewood", "role": "bowler", "batting_order": 11, "batting_style": "Left-hand bat", "bowling_style": "Right-arm fast-medium", "is_captain": False, "is_keeper": False},
]


def _serialize_player(p: Player) -> Dict[str, Any]:
    return {
        "id": p.id,
        "team_id": p.team_id,
        "name": p.name,
        "role": p.role,
        "batting_order": p.batting_order,
        "batting_style": p.batting_style,
        "bowling_style": p.bowling_style,
        "is_captain": p.is_captain,
        "is_keeper": p.is_keeper,
    }


async def _get_or_create_team(
    session: AsyncSession,
    short_name: str,
    name: str,
    flag_emoji: str,
    color_hex: str,
    squad: List[Dict[str, Any]],
) -> Tuple[Team, List[Player]]:
    team = await session.scalar(select(Team).where(Team.short_name == short_name))
    if team is None:
        team = Team(
            name=name,
            short_name=short_name,
            flag_emoji=flag_emoji,
            color_hex=color_hex,
        )
        session.add(team)
        await session.flush()

    players = list(
        (
            await session.scalars(
                select(Player)
                .where(Player.team_id == team.id)
                .order_by(Player.batting_order.asc())
            )
        ).all()
    )
    if not players:
        for item in squad:
            p = Player(team_id=team.id, **item)
            session.add(p)
            players.append(p)
        await session.flush()
    return team, players


async def ensure_demo_match(session: AsyncSession, match_id: str = "demo") -> Match:
    """Idempotently seed India vs Australia T20 match 'demo' and return it."""
    existing = await session.scalar(select(Match).where(Match.id == match_id))
    if existing is not None:
        return existing

    ind, ind_players = await _get_or_create_team(
        session, "IND", "India", "🇮🇳", "#2563EB", INDIA_SQUAD
    )
    aus, aus_players = await _get_or_create_team(
        session, "AUS", "Australia", "🇦🇺", "#EAB308", AUSTRALIA_SQUAD
    )

    ind_dicts = [_serialize_player(p) for p in ind_players]
    aus_dicts = [_serialize_player(p) for p in aus_players]
    innings1_state = build_initial_innings_state(ind_dicts, aus_dicts)

    match = Match(
        id=match_id,
        title="India vs Australia — T20 International",
        format="T20",
        venue="Melbourne Cricket Ground",
        status="live",
        team1_id=ind.id,
        team2_id=aus.id,
        batting_team_id=ind.id,
        bowling_team_id=aus.id,
        toss_winner_id=ind.id,
        toss_decision="bat",
        game_cycle=1,
        last_seq=0,
        current_innings=1,
        overs_per_innings=20,
        target_runs=None,
        state_json={
            "innings": {"1": innings1_state},
            "players_by_team": {
                ind.id: ind_dicts,
                aus.id: aus_dicts,
            },
        },
    )
    session.add(match)
    await session.flush()

    innings1 = Innings(
        match_id=match.id,
        game_cycle=1,
        innings_number=1,
        batting_team_id=ind.id,
        bowling_team_id=aus.id,
    )
    session.add(innings1)
    await session.commit()
    await session.refresh(match)
    return match
