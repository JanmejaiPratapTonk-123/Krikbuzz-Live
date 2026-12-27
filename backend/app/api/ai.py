from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.ask_match import answer_match_question
from app.core.database import get_db
from app.schemas.ai import AskMatchRequest, AskMatchResponse

router = APIRouter(prefix="/api/matches", tags=["ai"])


@router.post("/{match_id}/ask", response_model=AskMatchResponse)
async def ask_the_match(
    match_id: str,
    payload: AskMatchRequest,
    session: AsyncSession = Depends(get_db),
) -> AskMatchResponse:
    return await answer_match_question(session, match_id=match_id, question=payload.question)
