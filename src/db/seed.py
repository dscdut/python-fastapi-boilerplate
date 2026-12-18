import asyncio

from src.core.config import settings
from src.db.seeds.user_seed import seed_admin, seed_users
from src.infrastructure.database.engine import engine
from src.infrastructure.database.session import SessionLocal


async def main() -> None:
    try:
        async with SessionLocal.begin() as session:
            if not settings.seed_admin_password:
                raise ValueError("Set SEED_ADMIN_PASSWORD in .env before seeding")
            await seed_admin(session, settings.seed_admin_password.get_secret_value())
            await seed_users(session)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
