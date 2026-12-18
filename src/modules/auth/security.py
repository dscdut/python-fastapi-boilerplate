from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
from pwdlib import PasswordHash
from starlette.concurrency import run_in_threadpool

from src.core.config import settings

ADMIN_EMAIL = "admin@gdgoc-dut.dev"
passwords = PasswordHash.recommended()


async def hash_password(password: str) -> str:
    return await run_in_threadpool(passwords.hash, password)


def issue_token(user_id: int) -> str:
    expires = datetime.now(UTC) + timedelta(minutes=30)
    return jwt.encode(
        {"sub": str(user_id), "exp": expires, "jti": uuid4().hex, "type": "access"},
        settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )


def read_token(token: str) -> int:
    claims = jwt.decode(
        token,
        settings.jwt_secret.get_secret_value(),
        algorithms=["HS256"],
        options={"require": ["exp", "sub"]},
    )
    if claims.get("type") != "access":
        raise jwt.InvalidTokenError
    return int(claims["sub"])
