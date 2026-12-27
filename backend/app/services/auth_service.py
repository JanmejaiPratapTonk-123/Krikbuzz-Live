import logging
from typing import Optional

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AuthError, ConflictError
from app.core.security import (
    create_access_token,
    hash_password_async,
    verify_password_async,
)
from app.models.user import User
from app.schemas.auth import AuthResponse, LoginRequest, SignupRequest, UserOut

logger = logging.getLogger(__name__)


async def register_fan(session: AsyncSession, payload: SignupRequest) -> AuthResponse:
    """Register a new fan user. Public signup never grants admin privileges."""
    existing = await session.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise ConflictError("An account with this email already exists")

    password_hash = await hash_password_async(payload.password)
    user = User(
        email=payload.email,
        name=payload.name,
        password_hash=password_hash,
        role="fan",
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError("An account with this email already exists") from exc

    await session.refresh(user)
    token = create_access_token(
        user_id=user.id, email=user.email, name=user.name, role=user.role
    )
    return AuthResponse(token=token, user=UserOut.model_validate(user))


async def authenticate_user(session: AsyncSession, payload: LoginRequest) -> AuthResponse:
    """Authenticate an existing user and return a JWT."""
    user = await session.scalar(select(User).where(User.email == payload.email))
    if user is None:
        raise AuthError("Invalid email or password")

    valid = await verify_password_async(payload.password, user.password_hash)
    if not valid:
        raise AuthError("Invalid email or password")

    token = create_access_token(
        user_id=user.id, email=user.email, name=user.name, role=user.role
    )
    return AuthResponse(token=token, user=UserOut.model_validate(user))


async def get_user_by_id(session: AsyncSession, user_id: str) -> Optional[User]:
    return await session.scalar(select(User).where(User.id == user_id))


async def ensure_configured_admin(session: AsyncSession) -> None:
    """Provision an admin account securely from environment variables if configured."""
    settings = get_settings()
    email = settings.admin_email.strip().lower()
    password = settings.admin_password
    if not email or not password:
        return

    existing = await session.scalar(select(User).where(User.email == email))
    if existing is not None:
        if existing.role != "admin":
            existing.role = "admin"
            await session.commit()
            logger.info("Promoted configured admin account: %s", email)
        return

    password_hash = await hash_password_async(password)
    admin = User(
        email=email,
        name=settings.admin_name or "Match Admin",
        password_hash=password_hash,
        role="admin",
    )
    session.add(admin)
    await session.commit()
    logger.info("Provisioned configured admin account: %s", email)
