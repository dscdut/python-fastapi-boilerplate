from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncConnection,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from src.app import create_app
from src.core.config import settings
from src.db.migrations.runner import run_migrations
from src.infrastructure.database import session as db_session


@pytest.fixture
async def connection() -> AsyncIterator[AsyncConnection]:
    engine = create_async_engine(settings.database_url)
    schema = f"test_{uuid4().hex}"
    try:
        async with engine.connect() as connection:
            # A private schema and outer transaction keep tests away from development data.
            await connection.begin()
            await connection.execute(text(f"CREATE SCHEMA {schema}"))
            await connection.execute(text(f"SET LOCAL search_path TO {schema}"))
            yield connection
            await connection.rollback()
    finally:
        await engine.dispose()


@pytest.fixture
async def anonymous(connection: AsyncConnection, monkeypatch) -> AsyncIterator[AsyncClient]:
    app = create_app()
    raw = await connection.get_raw_connection()
    await run_migrations(raw.driver_connection)

    factory = async_sessionmaker(
        connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
    )
    monkeypatch.setattr(db_session, "SessionLocal", factory)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        yield http


@pytest.fixture
async def client(anonymous: AsyncClient, connection: AsyncConnection):
    from src.db.seeds.user_seed import seed_admin
    from src.modules.auth.security import ADMIN_EMAIL

    password = "admin-test-password"
    async with AsyncSession(connection, join_transaction_mode="create_savepoint") as session:
        await seed_admin(session, password)
        await session.commit()
    response = await anonymous.post(
        "/api/v1/auth/login", data={"username": ADMIN_EMAIL, "password": password}
    )
    anonymous.headers["Authorization"] = "Bearer " + response.json()["access_token"]
    return anonymous
