import logging
import re
from typing import List

from pydantic import BaseModel, Field
from sqlalchemy import select

from app.ai.client import gemini_client
from app.core.database import session_scope
from app.models.match import Ball, Innings, InningsSummary, Match, Team
from app.services.pubsub import event_bus
from app.simulator.engine import calculate_crr, format_overs

logger = logging.getLogger(__name__)


class InningsSummaryOutput(BaseModel):
    summary_text: str = Field(..., min_length=15, max_length=400)
    highlights: List[str] = Field(..., min_length=3, max_length=3)


def _extract_numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text))


async def generate_innings_summary(
    match_id: str, game_cycle: int, innings_number: int
) -> None:
    """
    Generate, validate against DB records, store, and broadcast an innings summary
    with exactly 3 factual highlights.
    """
    async with session_scope() as session:
        existing = await session.scalar(
            select(InningsSummary).where(
                InningsSummary.match_id == match_id,
                InningsSummary.game_cycle == game_cycle,
                InningsSummary.innings_number == innings_number,
            )
        )
        if existing is not None:
            return

        match = await session.scalar(select(Match).where(Match.id == match_id))
        inn = await session.scalar(
            select(Innings).where(
                Innings.match_id == match_id,
                Innings.game_cycle == game_cycle,
                Innings.innings_number == innings_number,
            )
        )
        if match is None or inn is None:
            return

        bat_team = await session.scalar(select(Team).where(Team.id == inn.batting_team_id))
        bowl_team = await session.scalar(select(Team).where(Team.id == inn.bowling_team_id))
        bat_name = bat_team.name if bat_team else "Batting Team"
        bowl_name = bowl_team.name if bowl_team else "Bowling Team"

        balls = (
            await session.scalars(
                select(Ball).where(
                    Ball.match_id == match_id,
                    Ball.game_cycle == game_cycle,
                    Ball.innings_number == innings_number,
                )
            )
        ).all()
        fours = sum(1 for b in balls if b.is_four)
        sixes = sum(1 for b in balls if b.is_six)

        inn_state = (match.state_json or {}).get("innings", {}).get(str(innings_number), {})
        batters = [b for b in inn_state.get("batters", {}).values() if b.get("did_bat")]
        bowlers = [
            bw
            for bw in inn_state.get("bowlers", {}).values()
            if bw.get("legal_balls", 0) > 0 or bw.get("runs", 0) > 0
        ]

        batters.sort(key=lambda b: (-b["runs"], b["balls"]))
        bowlers.sort(key=lambda bw: (-bw["wickets"], bw["runs"]))

        overs_disp = format_overs(inn.legal_balls)
        crr = calculate_crr(inn.total_runs, inn.legal_balls)

        h1 = (
            f"{bat_name} posted {inn.total_runs}/{inn.wickets} in {overs_disp} overs "
            f"(CRR {crr:.2f})."
        )
        if batters:
            tb = batters[0]
            h2 = (
                f"Top batter: {tb['name']} scored {tb['runs']} off {tb['balls']} balls "
                f"({tb['fours']} fours, {tb['sixes']} sixes)."
            )
        else:
            h2 = f"Extras contributed {inn.extras_total} runs to the total."

        if bowlers and bowlers[0]["wickets"] > 0:
            tw = bowlers[0]
            h3 = (
                f"Standout bowler: {tw['name']} claimed {tw['wickets']}/{tw['runs']} "
                f"in {format_overs(tw['legal_balls'])} overs ({fours} fours, {sixes} sixes in innings)."
            )
        else:
            h3 = f"Boundary count: {fours} fours and {sixes} sixes across the innings."

        deterministic_highlights = [h1, h2, h3]
        deterministic_summary = (
            f"{bat_name} finished Innings {innings_number} on {inn.total_runs}/{inn.wickets} "
            f"in {overs_disp} overs against {bowl_name}."
        )

        final_summary = deterministic_summary
        final_highlights = deterministic_highlights
        source = "template"

        if gemini_client.is_available():
            allowed_numbers = _extract_numbers(" ".join([deterministic_summary, *deterministic_highlights]))
            prompt = (
                f"Verified Innings {innings_number} Facts:\n"
                f"{deterministic_summary}\n"
                f"1. {h1}\n2. {h2}\n3. {h3}\n"
                "Write a concise 1-2 sentence innings summary and exactly 3 factual highlights "
                "using ONLY the numbers and player names provided."
            )
            ai_res = await gemini_client.generate_structured(
                prompt=prompt,
                system_instruction=(
                    "You are a cricket analyst. Summarize the innings strictly from the provided "
                    "facts. Return JSON with summary_text and exactly 3 highlights. Never invent numbers."
                ),
                response_schema=InningsSummaryOutput,
                temperature=0.2,
            )
            if ai_res is not None and len(ai_res.highlights) == 3:
                ai_nums = _extract_numbers(
                    " ".join([ai_res.summary_text, *ai_res.highlights])
                )
                # Ensure no ungrounded numbers were hallucinated
                if ai_nums.issubset(allowed_numbers | {str(innings_number)}):
                    final_summary = ai_res.summary_text.strip()
                    final_highlights = [h.strip() for h in ai_res.highlights]
                    source = "gemini"

        summary_row = InningsSummary(
            match_id=match_id,
            innings_id=inn.id,
            game_cycle=game_cycle,
            innings_number=innings_number,
            summary_text=final_summary,
            highlights_json=final_highlights,
            source=source,
        )
        session.add(summary_row)
        await session.commit()

    await event_bus.publish(
        match_id,
        {
            "type": "innings_summary",
            "match_id": match_id,
            "game_cycle": game_cycle,
            "innings": innings_number,
            "summary_text": final_summary,
            "highlights": final_highlights,
            "source": source,
        },
    )
