from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.models import User


class EmailAlreadyExists(Exception):
    pass


class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list(self, offset: int, limit: int) -> list[User]:
        query = select(User).order_by(User.id).offset(offset).limit(limit)
        return list(await self.session.scalars(query))

    async def get(self, user_id: int) -> User | None:
        return await self.session.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        return await self.session.scalar(select(User).where(User.email == email))

    async def save(self, user: User) -> User:
        self.session.add(user)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            # PostgreSQL unique_violation. Email is the only user-supplied unique key.
            if getattr(exc.orig, "sqlstate", None) == "23505":
                raise EmailAlreadyExists from exc
            raise
        return user

    async def delete(self, user: User) -> None:
        await self.session.delete(user)
        await self.session.flush()
