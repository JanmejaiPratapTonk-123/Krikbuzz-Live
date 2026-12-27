from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.models.match import Ball, Innings, Match
from app.models.prediction import Prediction
from app.models.user import User
from app.schemas.prediction import (
    CreatePredictionRequest,
    LeaderboardEntryOut,
    LeaderboardResponse,
    PredictionOut,
    UpcomingOverWindowOut,
)
from app.services.match_service import get_match_lock

BUCKET_ORDER = {"0-5": 0, "6-10": 1, "11+": 2}


def runs_to_bucket(runs: int) -> str:
    if runs <= 5:
        return "0-5"
    if runs <= 10:
        return "6-10"
    return "11+"


def calculate_prediction_points(predicted_bucket: str, actual_runs: int) -> tuple[int, str]:
    actual_bucket = runs_to_bucket(actual_runs)
    pred_idx = BUCKET_ORDER[predicted_bucket]
    actual_idx = BUCKET_ORDER[actual_bucket]
    diff = abs(pred_idx - actual_idx)
    if diff == 0:
        return 10, actual_bucket
    if diff == 1:
        return 3, actual_bucket
    return 0, actual_bucket


def _to_prediction_out(p: Prediction) -> PredictionOut:
    return PredictionOut(
        id=p.id,
        match_id=p.match_id,
        game_cycle=p.game_cycle,
        user_id=p.user_id,
        innings=p.innings_number,
        over=p.over_number,
        bucket=p.bucket,
        actual_runs=p.actual_runs,
        actual_bucket=p.actual_bucket,
        points_awarded=p.points_awarded,
        is_scored=p.is_scored,
        scored_at=p.scored_at,
        created_at=p.created_at,
    )


async def submit_prediction(
    session: AsyncSession,
    match_id: str,
    user: User,
    payload: CreatePredictionRequest,
) -> PredictionOut:
    """Create a prediction safely under the per-match lock so over-start races cannot occur."""
    settings = get_settings()
    async with get_match_lock(match_id):
        stmt = select(Match).where(Match.id == match_id)
        if settings.is_postgres:
            stmt = stmt.with_for_update()
        match = await session.scalar(stmt)
        if match is None:
            raise NotFoundError(f"Match '{match_id}' not found")

        if payload.over > match.overs_per_innings:
            raise ValidationDomainError(
                f"Over must be between 1 and {match.overs_per_innings}"
            )
        if match.status == "completed":
            raise ConflictError("Match has completed; wait for next cycle")
        if payload.innings < match.current_innings:
            raise ConflictError("Selected innings has already finished")

        if payload.innings == match.current_innings:
            inn = await session.scalar(
                select(Innings).where(
                    Innings.match_id == match.id,
                    Innings.game_cycle == match.game_cycle,
                    Innings.innings_number == payload.innings,
                )
            )
            if inn is not None:
                if inn.is_completed:
                    raise ConflictError("Selected innings has already finished")
                if inn.legal_balls > (payload.over - 1) * 6:
                    raise ConflictError(f"Over {payload.over} has already started")
                ball_in_over = await session.scalar(
                    select(Ball.id)
                    .where(
                        Ball.match_id == match.id,
                        Ball.game_cycle == match.game_cycle,
                        Ball.innings_number == payload.innings,
                        Ball.over_number == payload.over,
                    )
                    .limit(1)
                )
                if ball_in_over is not None:
                    raise ConflictError(f"Over {payload.over} has already started")

        existing = await session.scalar(
            select(Prediction).where(
                Prediction.match_id == match.id,
                Prediction.game_cycle == match.game_cycle,
                Prediction.user_id == user.id,
                Prediction.innings_number == payload.innings,
                Prediction.over_number == payload.over,
            )
        )
        if existing is not None:
            raise ConflictError(
                f"You already predicted over {payload.over} of innings {payload.innings}"
            )

        prediction = Prediction(
            match_id=match.id,
            game_cycle=match.game_cycle,
            user_id=user.id,
            innings_number=payload.innings,
            over_number=payload.over,
            bucket=payload.bucket,
        )
        session.add(prediction)
        try:
            await session.commit()
        except IntegrityError as exc:
            await session.rollback()
            raise ConflictError("Duplicate prediction for this over") from exc

        await session.refresh(prediction)
        return _to_prediction_out(prediction)


async def score_over_predictions(
    session: AsyncSession,
    match_id: str,
    game_cycle: int,
    innings_number: int,
    over_number: int,
    over_runs: int,
) -> Optional[Dict[str, Any]]:
    """
    Idempotently score all unscored predictions for a completed over.
    Returns a leaderboard WebSocket event payload if any predictions were scored.
    """
    preds = (
        await session.scalars(
            select(Prediction).where(
                Prediction.match_id == match_id,
                Prediction.game_cycle == game_cycle,
                Prediction.innings_number == innings_number,
                Prediction.over_number == over_number,
                Prediction.is_scored == False,  # noqa: E712
            )
        )
    ).all()

    if not preds:
        return None

    now = datetime.now(timezone.utc)
    points, actual_bucket = calculate_prediction_points(preds[0].bucket, over_runs)
    for pred in preds:
        if pred.is_scored:
            continue
        pts, bucket_str = calculate_prediction_points(pred.bucket, over_runs)
        pred.actual_runs = over_runs
        pred.actual_bucket = bucket_str
        pred.points_awarded = pts
        pred.is_scored = True
        pred.scored_at = now

    await session.flush()
    lb = await get_leaderboard(session, match_id=match_id, current_user=None)
    return {
        "type": "leaderboard",
        "match_id": match_id,
        "game_cycle": game_cycle,
        "innings": innings_number,
        "over": over_number,
        "actual_runs": over_runs,
        "actual_bucket": actual_bucket,
        "entries": [e.model_dump(mode="json") for e in lb.entries],
    }


async def compute_upcoming_over(
    session: AsyncSession, match: Match, user_id: Optional[str] = None
) -> Optional[UpcomingOverWindowOut]:
    if match.status == "completed":
        return None

    inn = await session.scalar(
        select(Innings).where(
            Innings.match_id == match.id,
            Innings.game_cycle == match.game_cycle,
            Innings.innings_number == match.current_innings,
        )
    )
    if inn is None or inn.is_completed:
        return None

    current_over = (inn.legal_balls // 6) + 1
    first_ball_exists = await session.scalar(
        select(Ball.id)
        .where(
            Ball.match_id == match.id,
            Ball.game_cycle == match.game_cycle,
            Ball.innings_number == match.current_innings,
            Ball.over_number == current_over,
        )
        .limit(1)
    )
    target_over = current_over + 1 if first_ball_exists is not None else current_over
    target_innings = match.current_innings
    if target_over > match.overs_per_innings:
        if match.current_innings == 1:
            target_innings = 2
            target_over = 1
        else:
            return UpcomingOverWindowOut(
                game_cycle=match.game_cycle,
                innings=match.current_innings,
                over=match.overs_per_innings,
                is_open=False,
            )

    user_bucket: Optional[str] = None
    already_predicted = False
    if user_id is not None:
        existing = await session.scalar(
            select(Prediction).where(
                Prediction.match_id == match.id,
                Prediction.game_cycle == match.game_cycle,
                Prediction.user_id == user_id,
                Prediction.innings_number == target_innings,
                Prediction.over_number == target_over,
            )
        )
        if existing is not None:
            already_predicted = True
            user_bucket = existing.bucket

    return UpcomingOverWindowOut(
        game_cycle=match.game_cycle,
        innings=target_innings,
        over=target_over,
        is_open=True,
        already_predicted=already_predicted,
        user_bucket=user_bucket,
    )


async def get_leaderboard(
    session: AsyncSession,
    match_id: str,
    current_user: Optional[User] = None,
    limit: int = 50,
) -> LeaderboardResponse:
    match = await session.scalar(select(Match).where(Match.id == match_id))
    if match is None:
        raise NotFoundError(f"Match '{match_id}' not found")

    rows = (
        await session.execute(
            select(
                Prediction.user_id,
                User.name,
                func.coalesce(func.sum(Prediction.points_awarded), 0).label("total_points"),
                func.count(Prediction.id).label("total_predictions"),
            )
            .join(User, User.id == Prediction.user_id)
            .where(Prediction.match_id == match_id)
            .group_by(Prediction.user_id, User.name)
        )
    ).all()

    # Fetch scored and exact counts accurately across SQLite and PostgreSQL
    all_preds = (
        await session.scalars(
            select(Prediction).where(Prediction.match_id == match_id)
        )
    ).all()

    stats_by_user: Dict[str, Dict[str, int]] = {}
    for p in all_preds:
        st = stats_by_user.setdefault(
            p.user_id, {"scored": 0, "correct": 0}
        )
        if p.is_scored:
            st["scored"] += 1
            if p.points_awarded == 10:
                st["correct"] += 1

    entries_raw: List[Dict[str, Any]] = []
    for r in rows:
        st = stats_by_user.get(r.user_id, {"scored": 0, "correct": 0})
        scored = st["scored"]
        correct = st["correct"]
        acc = round((correct * 100.0) / scored, 1) if scored > 0 else 0.0
        entries_raw.append(
            {
                "user_id": r.user_id,
                "name": r.name,
                "total_points": int(r.total_points or 0),
                "total_predictions": int(r.total_predictions or 0),
                "scored_predictions": scored,
                "correct_predictions": correct,
                "accuracy_pct": acc,
            }
        )

    entries_raw.sort(
        key=lambda e: (
            -e["total_points"],
            -e["correct_predictions"],
            -e["accuracy_pct"],
            e["name"].lower(),
        )
    )

    entries: List[LeaderboardEntryOut] = []
    current_user_entry: Optional[LeaderboardEntryOut] = None
    for idx, item in enumerate(entries_raw, start=1):
        entry = LeaderboardEntryOut(rank=idx, **item)
        if idx <= limit:
            entries.append(entry)
        if current_user is not None and item["user_id"] == current_user.id:
            current_user_entry = entry

    if current_user is not None and current_user_entry is None:
        current_user_entry = LeaderboardEntryOut(
            rank=len(entries_raw) + 1,
            user_id=current_user.id,
            name=current_user.name,
            total_points=0,
            total_predictions=0,
            scored_predictions=0,
            correct_predictions=0,
            accuracy_pct=0.0,
        )

    upcoming = await compute_upcoming_over(
        session, match, user_id=current_user.id if current_user else None
    )

    return LeaderboardResponse(
        match_id=match.id,
        game_cycle=match.game_cycle,
        entries=entries,
        current_user=current_user_entry,
        upcoming=upcoming,
    )


async def get_user_predictions(
    session: AsyncSession, match_id: str, user: User
) -> tuple[List[PredictionOut], Optional[UpcomingOverWindowOut]]:
    match = await session.scalar(select(Match).where(Match.id == match_id))
    if match is None:
        raise NotFoundError(f"Match '{match_id}' not found")

    preds = (
        await session.scalars(
            select(Prediction)
            .where(Prediction.match_id == match_id, Prediction.user_id == user.id)
            .order_by(Prediction.created_at.desc())
            .limit(100)
        )
    ).all()
    upcoming = await compute_upcoming_over(session, match, user_id=user.id)
    return [_to_prediction_out(p) for p in preds], upcoming
