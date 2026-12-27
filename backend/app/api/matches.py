from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.core.database import get_db
from app.models.user import User
from app.schemas.match import (
    BallsResponse,
    MatchDetailOut,
    MatchListResponse,
    SimulateRequest,
)
from app.services.match_service import (
    get_balls_since,
    get_match_detail,
    list_matches_summary,
    step_match_delivery,
)

router = APIRouter(prefix="/api/matches", tags=["matches"])


@router.get("", response_model=MatchListResponse)
async def list_matches(session: AsyncSession = Depends(get_db)) -> MatchListResponse:
    matches = await list_matches_summary(session)
    return MatchListResponse(matches=matches)


@router.get("/{match_id}", response_model=MatchDetailOut)
async def get_match(
    match_id: str, session: AsyncSession = Depends(get_db)
) -> MatchDetailOut:
    return await get_match_detail(session, match_id)


@router.get("/{match_id}/scorecard", response_model=MatchDetailOut)
async def get_match_scorecard(
    match_id: str, session: AsyncSession = Depends(get_db)
) -> MatchDetailOut:
    return await get_match_detail(session, match_id)


@router.get("/{match_id}/balls", response_model=BallsResponse)
async def get_match_balls(
    match_id: str,
    since: int = Query(default=0, ge=0),
    limit: int = Query(default=500, ge=1, le=2000),
    session: AsyncSession = Depends(get_db),
) -> BallsResponse:
    balls = await get_balls_since(session, match_id=match_id, since=since, limit=limit)
    return BallsResponse(balls=balls)


@router.post("/{match_id}/simulate")
async def simulate_delivery(
    match_id: str,
    payload: SimulateRequest = SimulateRequest(),
    _admin: User = Depends(require_admin),
    session: AsyncSession = Depends(get_db),
) -> dict:
    """Admin-only endpoint advancing the match using the exact same cricket engine and locks."""
    generated = []
    for _ in range(payload.steps):
        res = await step_match_delivery(session, match_id=match_id, broadcast=True)
        generated.append(res["ball"].model_dump(mode="json"))
    return {"simulated": len(generated), "balls": generated}
