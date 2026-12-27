import asyncio
import logging
from typing import Optional
import uuid

from app.core.config import get_settings
from app.core.database import session_scope
from app.services.match_service import step_match_delivery
from app.services.pubsub import event_bus
from app.simulator.seed import ensure_demo_match

logger = logging.getLogger(__name__)


class MatchSimulatorRunner:
    """Always-live 2-second match simulator loop with distributed leader lock."""

    def __init__(self) -> None:
        self._task: Optional[asyncio.Task] = None
        self._running = False
        self._instance_id = str(uuid.uuid4())

    async def start(self) -> None:
        settings = get_settings()
        if not settings.simulator_enabled:
            logger.info("Simulator disabled by configuration")
            return
        if self._running:
            return

        async with session_scope() as session:
            await ensure_demo_match(session, match_id=settings.simulator_match_id)

        self._running = True
        self._task = asyncio.create_task(self._run_loop())
        logger.info(
            "Match simulator started (match=%s, interval=%.2fs, instance=%s)",
            settings.simulator_match_id,
            settings.simulator_interval_seconds,
            self._instance_id[:8],
        )

    async def stop(self) -> None:
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _run_loop(self) -> None:
        settings = get_settings()
        match_id = settings.simulator_match_id
        interval = max(0.2, settings.simulator_interval_seconds)
        lock_key = f"krikbuzz:sim:leader:{match_id}"
        ttl = max(5, int(interval * 3) + 2)

        while self._running:
            tick_start = asyncio.get_running_loop().time()
            try:
                is_leader = await event_bus.try_acquire_leader_lock(
                    lock_key, self._instance_id, ttl_seconds=ttl
                )
                if is_leader:
                    async with session_scope() as session:
                        await step_match_delivery(session, match_id=match_id, broadcast=True)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.exception("Simulator tick failed: %s", exc)

            elapsed = asyncio.get_running_loop().time() - tick_start
            sleep_for = max(0.05, interval - elapsed)
            try:
                await asyncio.sleep(sleep_for)
            except asyncio.CancelledError:
                break


simulator_runner = MatchSimulatorRunner()
