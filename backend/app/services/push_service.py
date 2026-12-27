import asyncio
import json
import logging
from typing import Any, Dict, Optional

from pywebpush import WebPushException, webpush
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import session_scope
from app.models.push import PushSubscription
from app.models.user import User
from app.schemas.push import (
    PushPreferencesRequest,
    PushSubscribeRequest,
    PushUnsubscribeRequest,
)

logger = logging.getLogger(__name__)


async def upsert_subscription(
    session: AsyncSession,
    payload: PushSubscribeRequest,
    user: Optional[User] = None,
) -> PushSubscription:
    existing = await session.scalar(
        select(PushSubscription).where(PushSubscription.endpoint == payload.endpoint)
    )
    if existing is not None:
        existing.p256dh = payload.keys.p256dh
        existing.auth = payload.keys.auth
        existing.match_id = payload.match_id
        existing.notify_wickets = payload.notify_wickets
        existing.notify_innings = payload.notify_innings
        if user is not None:
            existing.user_id = user.id
        await session.commit()
        await session.refresh(existing)
        return existing

    sub = PushSubscription(
        user_id=user.id if user else None,
        match_id=payload.match_id,
        endpoint=payload.endpoint,
        p256dh=payload.keys.p256dh,
        auth=payload.keys.auth,
        notify_wickets=payload.notify_wickets,
        notify_innings=payload.notify_innings,
    )
    session.add(sub)
    await session.commit()
    await session.refresh(sub)
    return sub


async def remove_subscription(
    session: AsyncSession, payload: PushUnsubscribeRequest
) -> bool:
    res = await session.execute(
        delete(PushSubscription).where(PushSubscription.endpoint == payload.endpoint)
    )
    await session.commit()
    return (res.rowcount or 0) > 0


async def update_preferences(
    session: AsyncSession, payload: PushPreferencesRequest
) -> Optional[PushSubscription]:
    existing = await session.scalar(
        select(PushSubscription).where(PushSubscription.endpoint == payload.endpoint)
    )
    if existing is None:
        return None
    existing.notify_wickets = payload.notify_wickets
    existing.notify_innings = payload.notify_innings
    await session.commit()
    await session.refresh(existing)
    return existing


def _send_single_push(
    endpoint: str,
    p256dh: str,
    auth: str,
    payload_json: str,
    vapid_private_key: str,
    vapid_claims_email: str,
) -> Optional[int]:
    try:
        webpush(
            subscription_info={
                "endpoint": endpoint,
                "keys": {"p256dh": p256dh, "auth": auth},
            },
            data=payload_json,
            vapid_private_key=vapid_private_key,
            vapid_claims={"sub": vapid_claims_email},
            ttl=60,
        )
        return 201
    except WebPushException as exc:
        status_code = exc.response.status_code if exc.response is not None else None
        logger.debug("WebPush failed (%s): %s", status_code, exc)
        return status_code
    except Exception as exc:
        logger.debug("WebPush error: %s", exc)
        return None


async def send_wicket_push_alerts(ctx: Dict[str, Any]) -> None:
    if not ctx.get("is_wicket"):
        return
    settings = get_settings()
    if not (settings.vapid_public_key and settings.vapid_private_key):
        return

    match_id = ctx["match_id"]
    payload_json = json.dumps(
        {
            "title": f"WICKET! {ctx['batting_team']} {ctx['score_runs']}/{ctx['score_wickets']}",
            "body": (
                f"{ctx['batter_name']} out ({ctx.get('dismissal_text') or 'wicket'}) "
                f"by {ctx['bowler_name']} ({ctx['overs_display']} ov)"
            ),
            "tag": f"wicket-{match_id}-{ctx['seq']}",
            "url": "/",
        }
    )

    async with session_scope() as session:
        subs = (
            await session.scalars(
                select(PushSubscription).where(
                    PushSubscription.match_id == match_id,
                    PushSubscription.notify_wickets == True,  # noqa: E712
                )
            )
        ).all()
        if not subs:
            return

        expired_endpoints = []
        for sub in subs:
            status_code = await asyncio.to_thread(
                _send_single_push,
                sub.endpoint,
                sub.p256dh,
                sub.auth,
                payload_json,
                settings.vapid_private_key,
                settings.vapid_claims_email,
            )
            if status_code in (404, 410):
                expired_endpoints.append(sub.endpoint)

        if expired_endpoints:
            await session.execute(
                delete(PushSubscription).where(
                    PushSubscription.endpoint.in_(expired_endpoints)
                )
            )
            await session.commit()
