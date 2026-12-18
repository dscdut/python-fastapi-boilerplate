from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from starlette.concurrency import run_in_threadpool

from src.infrastructure.database.models import User
from src.infrastructure.database.session import Session
from src.modules.user.repository import UserRepository
from src.modules.user.schemas import UserCreate, UserResponse
from src.modules.user.service import UserService

from .dependencies import CurrentUser
from .security import passwords
from .tokens import RefreshRequest, TokenPair, consume_token, start_session

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/refresh", response_model=TokenPair)
async def refresh(data: RefreshRequest, session: Session, response: Response):
    response.headers["Cache-Control"] = "no-store"
    pair = await consume_token(session, data.refresh_token.get_secret_value())
    if pair is None:
        # Return normally so the transaction commits any replay revocation.
        return JSONResponse({"detail": "Invalid or expired refresh token"}, status_code=401)
    return pair


@router.post("/logout", status_code=204)
async def logout(data: RefreshRequest, session: Session) -> None:
    await consume_token(session, data.refresh_token.get_secret_value(), logout=True)


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(data: UserCreate, session: Session) -> User:
    return await UserService(UserRepository(session)).create(data)


@router.post("/login", summary="Sign in using email as username")
async def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()], session: Session, response: Response
) -> TokenPair:
    response.headers["Cache-Control"] = "no-store"
    account = await UserRepository(session).get_by_email(form.username.strip().lower())
    if not account or not account.password_hash:
        await run_in_threadpool(passwords.hash, form.password)
    elif await run_in_threadpool(passwords.verify, form.password, account.password_hash):
        return await start_session(session, account.id)
    raise HTTPException(401, "Invalid email or password", headers={"WWW-Authenticate": "Bearer"})


@router.get("/me", response_model=UserResponse)
async def me(user: CurrentUser) -> User:
    return user
