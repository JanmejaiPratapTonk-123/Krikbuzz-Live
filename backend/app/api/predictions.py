from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_optional_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.prediction import (
    CreatePredictionRequest,
    LeaderboardResponse,
    MyPredictionsResponse,
    PredictionOut,
)
from app.services.prediction_service import (
    get_leaderboard,
    get_user_predictions,
    submit_prediction,
)

router = APIRouter(prefix="/api/matches", tags=["predictions"])


@router.post(
    "/{match_id}/predictions",
    response_model=PredictionOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_prediction(
    match_id: str,
    payload: CreatePredictionRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> PredictionOut:
    return await submit_prediction(session, match_id=match_id, user=current_user, payload=payload)


@router.get("/{match_id}/leaderboard", response_model=LeaderboardResponse)
async def match_leaderboard(
    match_id: str,
    current_user: User | None = Depends(get_optional_user),
    session: AsyncSession = Depends(get_db),
) -> LeaderboardResponse:
    return await get_leaderboard(session, match_id=match_id, current_user=current_user)


@router.get("/{match_id}/predictions/me", response_model=MyPredictionsResponse)
async def my_predictions(
    match_id: str,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> MyPredictionsResponse:
    preds, upcoming = await get_user_predictions(session, match_id=match_id, user=current_user)
    return MyPredictionsResponse(predictions=preds, upcoming=upcoming)
