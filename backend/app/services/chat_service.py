from typing import List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.moderation import moderate_chat_message, sanitize_chat_text
from app.core.exceptions import ModerationError, NotFoundError
from app.models.chat import ChatMessage
from app.models.match import Match
from app.models.user import User
from app.schemas.chat import ChatMessageOut, CreateChatMessageRequest
from app.services.pubsub import event_bus
from app.services.rate_limiter import rate_limiter


async def post_chat_message(
    session: AsyncSession,
    match_id: str,
    user: User,
    payload: CreateChatMessageRequest,
) -> ChatMessageOut:
    match = await session.scalar(select(Match.id).where(Match.id == match_id))
    if match is None:
        raise NotFoundError(f"Match '{match_id}' not found")

    # 1. Concurrent-safe rate limit: max 5 messages per 10 seconds per user
    await rate_limiter.check_and_consume(
        key=f"chat:{user.id}", limit=5, window_seconds=10
    )

    # 2. Deterministic + AI moderation (never broadcast rejected messages)
    decision = await moderate_chat_message(payload.text)
    if not decision.allowed:
        raise ModerationError(
            message=decision.reason or "Message rejected by moderation",
            category=decision.category,
        )

    safe_text = sanitize_chat_text(payload.text)

    msg = ChatMessage(
        match_id=match_id,
        user_id=user.id,
        user_name=user.name,
        text=safe_text,
        moderation_status="approved",
    )
    session.add(msg)
    await session.commit()
    await session.refresh(msg)

    out = ChatMessageOut.model_validate(msg)
    await event_bus.publish(
        match_id,
        {
            "type": "chat",
            **out.model_dump(mode="json"),
        },
    )
    return out


async def get_chat_history(
    session: AsyncSession, match_id: str, limit: int = 50
) -> List[ChatMessageOut]:
    match = await session.scalar(select(Match.id).where(Match.id == match_id))
    if match is None:
        raise NotFoundError(f"Match '{match_id}' not found")

    rows = (
        await session.scalars(
            select(ChatMessage)
            .where(
                ChatMessage.match_id == match_id,
                ChatMessage.moderation_status == "approved",
            )
            .order_by(ChatMessage.created_at.desc())
            .limit(limit)
        )
    ).all()
    return [ChatMessageOut.model_validate(r) for r in reversed(rows)]
