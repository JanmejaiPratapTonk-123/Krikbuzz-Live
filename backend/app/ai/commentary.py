from collections import OrderedDict
import logging
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field
from sqlalchemy import select

from app.ai.client import gemini_client
from app.core.database import session_scope
from app.models.commentary import Commentary
from app.services.match_service import build_template_commentary
from app.services.pubsub import event_bus
from app.simulator.engine import DeliveryOutcome

logger = logging.getLogger(__name__)


class CommentaryOutput(BaseModel):
    line: str = Field(..., min_length=5, max_length=240)


class CommentaryCache:
    """Bounded LRU cache storing reusable validated commentary lines per outcome pattern."""

    def __init__(self, max_keys: int = 128) -> None:
        self._store: OrderedDict[str, List[str]] = OrderedDict()
        self._max_keys = max_keys

    def get_variant(self, key: str, seq: int) -> Optional[str]:
        variants = self._store.get(key)
        if not variants:
            return None
        self._store.move_to_end(key)
        return variants[seq % len(variants)]

    def add_variant(self, key: str, line: str) -> None:
        variants = self._store.setdefault(key, [])
        if line not in variants:
            variants.append(line)
        if len(variants) > 3:
            variants.pop(0)
        self._store.move_to_end(key)
        while len(self._store) > self._max_keys:
            self._store.popitem(last=False)


_commentary_cache = CommentaryCache()


def _validate_commentary_line(line: str, ctx: Dict[str, Any]) -> bool:
    cleaned = line.strip()
    if not cleaned or len(cleaned) > 240:
        return False
    lower = cleaned.lower()
    # Prevent blatant contradictions against actual delivery facts
    if not ctx["is_wicket"] and ("wicket!" in lower or "bowled him" in lower or "clean bowled" in lower):
        return False
    if not ctx["is_six"] and "six!" in lower:
        return False
    if not ctx["is_four"] and "four!" in lower and ctx["runs_off_bat"] != 4:
        return False
    return True


def _format_cached_line(overs_display: str, text: str) -> str:
    # Ensure leading over stamp matches current delivery
    if ":" in text and text.split(":", 1)[0].replace(".", "").isdigit():
        body = text.split(":", 1)[1].strip()
        return f"{overs_display}: {body}"
    return f"{overs_display}: {text}"


async def generate_and_broadcast_commentary(ctx: Dict[str, Any]) -> None:
    """
    Background task: generates grounded AI commentary for a delivery without ever
    blocking live ball broadcasts, stores it in DB, and broadcasts a commentary update.
    """
    match_id: str = ctx["match_id"]
    seq: int = ctx["seq"]
    overs_display: str = ctx["overs_display"]
    outcome = DeliveryOutcome(
        runs_off_bat=ctx["runs_off_bat"],
        extras=ctx["extras"],
        extra_type=ctx["extra_type"],
        is_legal=ctx["extra_type"] is None,
        is_wicket=ctx["is_wicket"],
        wicket_type=ctx["wicket_type"],
    )
    fallback_text = build_template_commentary(
        batter_name=ctx["batter_name"],
        bowler_name=ctx["bowler_name"],
        outcome=outcome,
        overs_display=overs_display,
        score_runs=ctx["score_runs"],
        score_wickets=ctx["score_wickets"],
        dismissal_text=ctx.get("dismissal_text"),
    )

    cache_key = f"{ctx['event_label']}|{ctx['batter_name']}|{ctx['bowler_name']}"
    final_text = fallback_text
    source = "template"

    # Reuse cached validated variant for routine non-wicket balls to minimize API quota usage
    if not ctx["is_wicket"]:
        cached = _commentary_cache.get_variant(cache_key, seq)
        if cached is not None:
            final_text = _format_cached_line(overs_display, cached)
            source = "cached"

    if source == "template" and gemini_client.is_available():
        facts = (
            f"Over: {overs_display}\n"
            f"Batting Team: {ctx['batting_team']}\n"
            f"Batter: {ctx['batter_name']}\n"
            f"Bowler: {ctx['bowler_name']}\n"
            f"Runs off bat: {ctx['runs_off_bat']}\n"
            f"Extras: {ctx['extras']} ({ctx['extra_type'] or 'none'})\n"
            f"Total runs on ball: {ctx['total_runs']}\n"
            f"Wicket: {ctx['is_wicket']} ({ctx.get('dismissal_text') or 'none'})\n"
            f"Current Score: {ctx['score_runs']}/{ctx['score_wickets']}"
        )
        system_instruction = (
            "You are a professional TV cricket commentator. Write ONE vivid, concise "
            "commentary sentence (max 25 words) describing ONLY the provided delivery facts. "
            "Never invent shots, fielder names, career stats, or records not in the facts."
        )
        ai_res = await gemini_client.generate_structured(
            prompt=facts,
            system_instruction=system_instruction,
            response_schema=CommentaryOutput,
            temperature=0.4,
        )
        if ai_res is not None and _validate_commentary_line(ai_res.line, ctx):
            line_clean = ai_res.line.strip()
            final_text = _format_cached_line(overs_display, line_clean)
            source = "gemini"
            if not ctx["is_wicket"]:
                _commentary_cache.add_variant(cache_key, line_clean)

    # Persist updated commentary and broadcast update
    async with session_scope() as session:
        row = await session.scalar(
            select(Commentary).where(
                Commentary.match_id == match_id, Commentary.seq == seq
            )
        )
        if row is not None:
            row.text = final_text
            row.source = source
            await session.commit()

    await event_bus.publish(
        match_id,
        {
            "type": "commentary",
            "match_id": match_id,
            "seq": seq,
            "text": final_text,
            "source": source,
        },
    )
