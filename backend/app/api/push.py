from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_optional_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.models.user import User
from app.schemas.push import (
    PushPreferencesRequest,
    PushSubscribeRequest,
    PushUnsubscribeRequest,
    VapidPublicKeyResponse,
)
from app.services.push_service import (
    remove_subscription,
    update_preferences,
    upsert_subscription,
)

router = APIRouter(prefix="/api/push", tags=["push"])


@router.get("/vapid-public-key", response_model=VapidPublicKeyResponse)
async def get_vapid_public_key() -> VapidPublicKeyResponse:
    settings = get_settings()
    enabled = bool(settings.vapid_public_key and settings.vapid_private_key)
    return VapidPublicKeyResponse(
        enabled=enabled,
        public_key=settings.vapid_public_key if enabled else "",
    )


@router.post("/subscribe", status_code=status.HTTP_201_CREATED)
async def subscribe_push(
    payload: PushSubscribeRequest,
    current_user: User | None = Depends(get_optional_user),
    session: AsyncSession = Depends(get_db),
) -> dict:
    sub = await upsert_subscription(session, payload, user=current_user)
    return {
        "subscribed": True,
        "id": sub.id,
        "notify_wickets": sub.notify_wickets,
        "notify_innings": sub.notify_innings,
    }


@router.post("/unsubscribe")
async def unsubscribe_push(
    payload: PushUnsubscribeRequest,
    session: AsyncSession = Depends(get_db),
) -> dict:
    removed = await remove_subscription(session, payload)
    return {"unsubscribed": removed}


@router.patch("/preferences")
async def patch_push_preferences(
    payload: PushPreferencesRequest,
    session: AsyncSession = Depends(get_db),
) -> dict:
    sub = await update_preferences(session, payload)
    if sub is None:
        raise NotFoundError("Push subscription not found")
    return {
        "notify_wickets": sub.notify_wickets,
        "notify_innings": sub.notify_innings,
    }
