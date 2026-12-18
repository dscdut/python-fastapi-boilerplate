from typing import Annotated

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

from src.infrastructure.database.models import User
from src.infrastructure.database.session import Session
from src.modules.user.repository import UserRepository

from .security import read_token

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(token: Annotated[str, Depends(oauth2)], session: Session) -> User:
    try:
        user_id = read_token(token)
    except (jwt.InvalidTokenError, ValueError):
        raise HTTPException(
            401, "Invalid or expired token", headers={"WWW-Authenticate": "Bearer"}
        ) from None
    user = await UserRepository(session).get(user_id)
    if not user or not user.password_hash:
        raise HTTPException(401, "Invalid account", headers={"WWW-Authenticate": "Bearer"})
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> None:
    if user.role != "admin":
        raise HTTPException(403, "Admin role required")
