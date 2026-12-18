from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.models import User
from src.modules.auth.security import ADMIN_EMAIL, hash_password
from src.modules.user.repository import UserRepository


async def seed_admin(session: AsyncSession, password: str) -> User:
    existing = await UserRepository(session).get_by_email(ADMIN_EMAIL)
    if existing:
        if existing.role != "admin" or not existing.password_hash:
            raise ValueError("Seed email already belongs to another account")
        return existing
    if not 12 <= len(password) <= 128:
        raise ValueError("Admin password must be 12-128 characters")
    admin = User(
        name="GDGoC Admin",
        email=ADMIN_EMAIL,
        role="admin",
        password_hash=await hash_password(password),
    )
    session.add(admin)
    await session.flush()
    return admin


async def seed_users(session: AsyncSession) -> None:
    users = [
        {"name": "Nguyễn An", "email": "an@example.com"},
        {"name": "Trần Bình", "email": "binh@example.com"},
    ]
    statement = insert(User).values(users).on_conflict_do_nothing(index_elements=[User.email])
    await session.execute(statement)
