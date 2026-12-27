import asyncio
from contextlib import asynccontextmanager
import logging
from typing import Any, Dict

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.ai.commentary import generate_and_broadcast_commentary
from app.ai.summary import generate_innings_summary
from app.api import ai as ai_router
from app.api import auth as auth_router
from app.api import chat as chat_router
from app.api import health as health_router
from app.api import matches as matches_router
from app.api import predictions as predictions_router
from app.api import push as push_router
from app.api import ws as ws_router
from app.core.config import get_settings
from app.core.database import dispose_database, get_engine, session_scope
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.models import Base
from app.services.auth_service import ensure_configured_admin
from app.services.match_service import match_hooks
from app.services.prediction_service import score_over_predictions
from app.services.pubsub import event_bus
from app.services.push_service import send_wicket_push_alerts
from app.simulator.runner import simulator_runner
from app.simulator.seed import ensure_demo_match
from app.websocket.manager import ws_manager

logger = logging.getLogger(__name__)


async def _handle_ball_async(ctx: Dict[str, Any]) -> None:
    await asyncio.gather(
        generate_and_broadcast_commentary(ctx),
        send_wicket_push_alerts(ctx),
        return_exceptions=True,
    )


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        engine = get_engine()
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        async with session_scope() as session:
            await ensure_configured_admin(session)
            await ensure_demo_match(session, match_id=settings.simulator_match_id)

        match_hooks.on_over_completed = score_over_predictions
        match_hooks.on_ball_async = _handle_ball_async
        match_hooks.on_innings_completed = generate_innings_summary

        event_bus.set_local_handler(ws_manager.broadcast_local)
        await event_bus.start()
        await simulator_runner.start()
        logger.info("%s started (env=%s)", settings.app_name, settings.environment)
        try:
            yield
        finally:
            await simulator_runner.stop()
            await event_bus.stop()
            await dispose_database()

    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(health_router.router)
    app.include_router(auth_router.router)
    app.include_router(matches_router.router)
    app.include_router(predictions_router.router)
    app.include_router(chat_router.router)
    app.include_router(ai_router.router)
    app.include_router(push_router.router)
    app.include_router(ws_router.router)
    return app


app = create_app()
