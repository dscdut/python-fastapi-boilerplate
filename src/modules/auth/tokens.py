import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from pydantic import BaseModel, SecretStr
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.infrastructure.database.models import RefreshSession

from .security import issue_token


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: SecretStr


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def rotate(row: RefreshSession) -> TokenPair:
    token = jwt.encode(
        {"sid": str(row.id), "jti": uuid4().hex, "type": "refresh", "exp": row.expires_at},
        settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )
    row.token_hash = digest(token)
    return TokenPair(access_token=issue_token(row.user_id), refresh_token=token)


async def start_session(db: AsyncSession, user_id: int) -> TokenPair:
    now = datetime.now(UTC)
    await db.execute(delete(RefreshSession).where(RefreshSession.expires_at <= now))
    row = RefreshSession(
        id=uuid4(), user_id=user_id, expires_at=now + timedelta(days=settings.refresh_token_days)
    )
    db.add(row)
    return rotate(row)


async def consume_token(db: AsyncSession, token: str, *, logout: bool = False) -> TokenPair | None:
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=["HS256"],
            options={"require": ["exp", "sid", "jti", "type"]},
        )
        if claims["type"] != "refresh":
            return None
        session_id = UUID(claims["sid"])
    except (jwt.InvalidTokenError, ValueError):
        return None

    row = await db.get(RefreshSession, session_id, with_for_update=True)
    if row is None:
        return None
    # A valid signature with an old hash means a rotated token was replayed.
    if (
        logout
        or row.expires_at <= datetime.now(UTC)
        or not secrets.compare_digest(row.token_hash, digest(token))
    ):
        await db.delete(row)
        return None
    return rotate(row)
