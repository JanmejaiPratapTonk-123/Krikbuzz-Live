import asyncio
from collections import deque
import time
from typing import Deque, Dict
import uuid

from app.core.exceptions import RateLimitError
from app.services.pubsub import event_bus


class SlidingWindowRateLimiter:
    """
    Concurrent-request-safe sliding window rate limiter.
    Uses atomic Redis ZSET Lua script when Redis is active, and per-key asyncio.Lock in memory.
    """

    def __init__(self) -> None:
        self._buckets: Dict[str, Deque[float]] = {}
        self._locks: Dict[str, asyncio.Lock] = {}

    def _get_lock(self, key: str) -> asyncio.Lock:
        lock = self._locks.get(key)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[key] = lock
        return lock

    async def check_and_consume(
        self, key: str, limit: int = 5, window_seconds: int = 10
    ) -> None:
        redis_client = event_bus.redis
        if redis_client is not None:
            try:
                now_ms = int(time.time() * 1000)
                window_ms = window_seconds * 1000
                member = f"{now_ms}:{uuid.uuid4().hex[:8]}"
                lua = """
                local key = KEYS[1]
                local now = tonumber(ARGV[1])
                local window = tonumber(ARGV[2])
                local limit = tonumber(ARGV[3])
                local member = ARGV[4]
                redis.call('ZREMRANGEBYSCORE', key, 0, now - window)
                local count = redis.call('ZCARD', key)
                if count >= limit then
                    return 0
                end
                redis.call('ZADD', key, now, member)
                redis.call('PEXPIRE', key, window)
                return 1
                """
                allowed = await redis_client.eval(
                    lua, 1, f"krikbuzz:rl:{key}", str(now_ms), str(window_ms), str(limit), member
                )
                if not allowed:
                    raise RateLimitError(
                        f"Rate limit exceeded: max {limit} messages per {window_seconds} seconds",
                        retry_after=window_seconds,
                    )
                return
            except RateLimitError:
                raise
            except Exception:
                # Fall back to local limiter if Redis transiently fails
                pass

        async with self._get_lock(key):
            now = time.monotonic()
            dq = self._buckets.setdefault(key, deque())
            cutoff = now - window_seconds
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= limit:
                retry = max(1, int(dq[0] + window_seconds - now) + 1)
                raise RateLimitError(
                    f"Rate limit exceeded: max {limit} messages per {window_seconds} seconds",
                    retry_after=retry,
                )
            dq.append(now)

    def reset(self) -> None:
        self._buckets.clear()
        self._locks.clear()


rate_limiter = SlidingWindowRateLimiter()
