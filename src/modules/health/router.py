import asyncio

import asyncpg
from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from src.infrastructure.database.session import Session

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("")
async def health():
    return {"status": "ok"}


@router.get("/ready")
async def ready(session: Session):
    try:
        async with asyncio.timeout(2):
            await session.execute(text("SELECT 1"))
    except (asyncpg.PostgresError, SQLAlchemyError, OSError, TimeoutError):
        raise HTTPException(503, "Database unavailable") from None
    return {"status": "ready"}
