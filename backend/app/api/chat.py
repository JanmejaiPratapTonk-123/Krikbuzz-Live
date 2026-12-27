from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.chat import ChatHistoryResponse, ChatMessageOut, CreateChatMessageRequest
from app.services.chat_service import get_chat_history, post_chat_message

router = APIRouter(prefix="/api/matches", tags=["chat"])


@router.get("/{match_id}/chat", response_model=ChatHistoryResponse)
async def list_chat_messages(
    match_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
) -> ChatHistoryResponse:
    messages = await get_chat_history(session, match_id=match_id, limit=limit)
    return ChatHistoryResponse(messages=messages)


@router.post(
    "/{match_id}/chat",
    response_model=ChatMessageOut,
    status_code=status.HTTP_201_CREATED,
)
async def send_chat_message(
    match_id: str,
    payload: CreateChatMessageRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ChatMessageOut:
    return await post_chat_message(session, match_id=match_id, user=current_user, payload=payload)
