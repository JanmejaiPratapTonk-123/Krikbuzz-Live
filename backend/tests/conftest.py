import os
from pathlib import Path
from typing import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("SIMULATOR_ENABLED", "false")
os.environ.setdefault("REDIS_URL", "")
os.environ.setdefault("GEMINI_API_KEY", "")
os.environ.setdefault("JWT_SECRET", "test-secret-key-at-least-32-characters-long")

from app.ai.client import gemini_client
from app.core.config import get_settings
from app.core.database import configure_database, dispose_database, get_engine, session_scope
from app.core.security import create_access_token, hash_password_async
from app.main import create_app
from app.models import Base, User
from app.services.match_service import match_hooks
from app.services.prediction_service import score_over_predictions
from app.services.pubsub import event_bus
from app.services.rate_limiter import rate_limiter
from app.simulator.seed import ensure_demo_match
from app.websocket.manager import ws_manager


@pytest_asyncio.fixture
async def app_ctx(tmp_path: Path):
    db_file = tmp_path / "test_krikbuzz.db"
    db_url = f"sqlite+aiosqlite:///{db_file.as_posix()}"
    os.environ["DATABASE_URL"] = db_url
    get_settings.cache_clear()
    configure_database(db_url)
    rate_limiter.reset()
    gemini_client.set_override_client(None)

    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_scope() as session:
        await ensure_demo_match(session, match_id="demo")

    match_hooks.on_over_completed = score_over_predictions
    match_hooks.on_ball_async = None
    match_hooks.on_innings_completed = None
    event_bus.set_local_handler(ws_manager.broadcast_local)
    app = create_app()
    yield app

    gemini_client.set_override_client(None)
    await dispose_database()


@pytest_asyncio.fixture
async def client(app_ctx) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app_ctx)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


@pytest_asyncio.fixture
async def admin_token(app_ctx) -> str:
    async with session_scope() as session:
        admin = User(
            email="admin@example.com",
            name="Test Admin",
            password_hash=await hash_password_async("AdminPass123!"),
            role="admin",
        )
        session.add(admin)
        await session.commit()
        await session.refresh(admin)
        return create_access_token(
            user_id=admin.id, email=admin.email, name=admin.name, role=admin.role
        )


@pytest_asyncio.fixture
async def fan_token(client: AsyncClient) -> str:
    res = await client.post(
        "/api/auth/signup",
        json={
            "email": "fan@example.com",
            "password": "FanPassword123!",
            "name": "Test Fan",
        },
    )
    assert res.status_code == 201
    return res.json()["token"]
