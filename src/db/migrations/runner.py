import asyncio
import hashlib
import re
from pathlib import Path

import asyncpg

from src.core.config import settings

MIGRATIONS_DIR = Path(__file__).parent
CREATE_HISTORY = """
CREATE TABLE IF NOT EXISTS _migrations (
    version TEXT PRIMARY KEY,
    checksum TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


def migration_files(directory: Path) -> list[Path]:
    files = sorted(directory.glob("*.sql"))
    numbers = set()
    for path in files:
        if not re.fullmatch(r"[0-9]{3}_[a-z0-9_]+\.sql", path.name):
            raise ValueError(f"Expected NNN_description.sql, got {path.name}")
        number = path.name[:3]
        if number in numbers:
            raise ValueError(f"Duplicate migration number: {number}")
        numbers.add(number)
    return files


async def run_migrations(conn: asyncpg.Connection, directory: Path = MIGRATIONS_DIR) -> None:
    files = migration_files(directory)
    await conn.execute(CREATE_HISTORY)
    rows = await conn.fetch("SELECT version, checksum FROM _migrations ORDER BY version")
    if [row["version"] for row in rows] != [path.stem for path in files[: len(rows)]]:
        raise ValueError("Migration history differs from disk. Restore the original files.")

    for index, path in enumerate(files):
        sql = path.read_text(encoding="utf-8")
        checksum = hashlib.sha256(sql.encode()).hexdigest()
        if index < len(rows):
            if rows[index]["checksum"] != checksum:
                raise ValueError(f"Applied migration was modified: {path.name}")
            print(f"Skip {path.name}")
            continue

        print(f"Apply {path.name}")
        async with conn.transaction():
            await conn.execute(sql)
            await conn.execute(
                "INSERT INTO _migrations (version, checksum) VALUES ($1, $2)",
                path.stem,
                checksum,
            )


async def main() -> None:
    conn = await asyncpg.connect(**settings.database_url.translate_connect_args(username="user"))
    try:
        # Serialize concurrent CLI runs. Closing the connection releases the lock.
        await conn.execute("SELECT pg_advisory_lock(hashtext('boilerplate_migrations'))")
        await run_migrations(conn)
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
