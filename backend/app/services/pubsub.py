import asyncio
import json
import logging
from typing import Any, Awaitable, Callable, Dict, Optional

import redis.asyncio as aioredis

from app.core.config import get_settings

logger = logging.getLogger(__name__)

MessageHandler = Callable[[str, Dict[str, Any]], Awaitable[None]]


class EventBus:
    """Pub/sub event bus supporting Redis multi-instance fan-out with in-memory fallback."""

    def __init__(self) -> None:
        self._redis: Optional[aioredis.Redis] = None
        self._pubsub: Optional[aioredis.client.PubSub] = None
        self._listener_task: Optional[asyncio.Task] = None
        self._local_handler: Optional[MessageHandler] = None
        self._running = False

    def set_local_handler(self, handler: MessageHandler) -> None:
        self._local_handler = handler

    @property
    def redis(self) -> Optional[aioredis.Redis]:
        return self._redis

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        settings = get_settings()
        if not settings.has_redis:
            logger.info("EventBus started in single-instance in-memory mode")
            return

        try:
            self._redis = aioredis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=3,
            )
            await self._redis.ping()
            self._pubsub = self._redis.pubsub()
            await self._pubsub.psubscribe("krikbuzz:match:*")
            self._listener_task = asyncio.create_task(self._listen_loop())
            logger.info("EventBus connected to Redis pub/sub")
        except Exception as exc:
            logger.warning(
                "Redis unavailable (%s); falling back to in-memory EventBus", exc
            )
            await self._cleanup_redis()

    async def stop(self) -> None:
        self._running = False
        if self._listener_task is not None:
            self._listener_task.cancel()
            try:
                await self._listener_task
            except asyncio.CancelledError:
                pass
            self._listener_task = None
        await self._cleanup_redis()

    async def _cleanup_redis(self) -> None:
        if self._pubsub is not None:
            try:
                await self._pubsub.close()
            except Exception:
                pass
            self._pubsub = None
        if self._redis is not None:
            try:
                await self._redis.aclose()
            except Exception:
                pass
            self._redis = None

    async def _listen_loop(self) -> None:
        assert self._pubsub is not None
        while self._running:
            try:
                message = await self._pubsub.get_message(
                    ignore_subscribe_messages=True, timeout=1.0
                )
                if message is None:
                    continue
                channel: str = message.get("channel", "")
                raw_data = message.get("data")
                if not raw_data:
                    continue
                match_id = channel.split("krikbuzz:match:", 1)[-1]
                payload = json.loads(raw_data)
                if self._local_handler is not None:
                    await self._local_handler(match_id, payload)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.warning("Redis pub/sub listener error: %s", exc)
                await asyncio.sleep(0.5)

    async def publish(self, match_id: str, event: Dict[str, Any]) -> None:
        """Publish an event to all backend instances (or local WS manager if no Redis)."""
        if self._redis is not None:
            try:
                await self._redis.publish(
                    f"krikbuzz:match:{match_id}", json.dumps(event, default=str)
                )
                return
            except Exception as exc:
                logger.warning("Redis publish failed (%s); delivering locally", exc)

        if self._local_handler is not None:
            await self._local_handler(match_id, event)

    async def try_acquire_leader_lock(
        self, key: str, owner_id: str, ttl_seconds: int = 6
    ) -> bool:
        """Distributed leader lock via Redis SET NX EX (returns True in single-instance mode)."""
        if self._redis is None:
            return True
        try:
            script = """
            if redis.call('get', KEYS[1]) == ARGV[1] then
                return redis.call('expire', KEYS[1], ARGV[2])
            else
                return redis.call('set', KEYS[1], ARGV[1], 'NX', 'EX', ARGV[2]) and 1 or 0
            end
            """
            res = await self._redis.eval(script, 1, key, owner_id, str(ttl_seconds))
            return bool(res)
        except Exception as exc:
            logger.warning("Redis leader lock check failed (%s); yielding", exc)
            return False


event_bus = EventBus()
