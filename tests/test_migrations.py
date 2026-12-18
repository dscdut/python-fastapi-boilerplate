from pathlib import Path

import asyncpg
import pytest
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession

from src.db.migrations.runner import run_migrations
from src.db.seeds.user_seed import seed_users


async def test_migrate_and_seed_twice(connection: AsyncConnection):
    db = (await connection.get_raw_connection()).driver_connection
    for _ in range(2):
        await run_migrations(db)
        async with AsyncSession(connection, join_transaction_mode="create_savepoint") as session:
            await seed_users(session)
            await session.commit()
    assert await db.fetchval("SELECT count(*) FROM users") == 2
    assert await db.fetchval("SELECT count(*) FROM roles") == 2
    assert await db.fetchval("SELECT count(*) FROM _migrations") == 4


async def test_rollback_and_detect_edits(connection: AsyncConnection, tmp_path: Path):
    db = (await connection.get_raw_connection()).driver_connection
    first = tmp_path / "001_init.sql"
    first.write_text("CREATE TABLE items (id INT);", encoding="utf-8")
    second = tmp_path / "002_fail.sql"
    second.write_text("INSERT INTO items VALUES (1); SELECT 1 / 0;", encoding="utf-8")
    with pytest.raises(asyncpg.DivisionByZeroError):
        await run_migrations(db, tmp_path)
    assert await db.fetchval("SELECT count(*) FROM items") == 0
    assert await db.fetchval("SELECT count(*) FROM _migrations") == 1

    first.write_text("SELECT 1;", encoding="utf-8")
    with pytest.raises(ValueError, match="modified"):
        await run_migrations(db, tmp_path)
