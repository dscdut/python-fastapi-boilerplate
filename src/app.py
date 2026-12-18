from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from src.core.cors import register_cors
from src.core.rate_limit import RateLimiter
from src.infrastructure.database.engine import engine
from src.modules.auth.router import router as auth_router
from src.modules.health.router import router as health_router
from src.modules.user.repository import EmailAlreadyExists
from src.modules.user.router import router as user_router
from src.modules.user.service import ProtectedAdmin, UserNotFound


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    try:
        yield
    finally:
        await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(title="GDGoC DUT FastAPI Boilerplate", lifespan=lifespan)
    register_cors(app)
    app.include_router(health_router)
    limiter = RateLimiter()
    for router in (auth_router, user_router):
        app.include_router(router, prefix="/api/v1", dependencies=[Depends(limiter.check)])

    @app.exception_handler(ProtectedAdmin)
    async def protected_admin(request: Request, exc: ProtectedAdmin) -> JSONResponse:
        return JSONResponse(status_code=403, content={"detail": "Protected admin account"})

    @app.exception_handler(UserNotFound)
    async def user_not_found(request: Request, exc: UserNotFound) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": "User not found"})

    @app.exception_handler(EmailAlreadyExists)
    async def email_conflict(request: Request, exc: EmailAlreadyExists) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": "Email already exists"})

    return app
