from src.infrastructure.database.models import User
from src.modules.auth.security import ADMIN_EMAIL, hash_password

from .repository import EmailAlreadyExists, UserRepository
from .schemas import UserCreate, UserUpdate


class ProtectedAdmin(Exception):
    pass


class UserNotFound(Exception):
    pass


class UserService:
    def __init__(self, repository: UserRepository):
        self.repository = repository

    async def list(self, offset: int, limit: int) -> list[User]:
        return await self.repository.list(offset, limit)

    async def get(self, user_id: int) -> User:
        user = await self.repository.get(user_id)
        if user is None:
            raise UserNotFound
        return user

    async def create(self, data: UserCreate) -> User:
        if data.email.lower() == ADMIN_EMAIL:
            raise EmailAlreadyExists
        user = User(
            name=data.name,
            email=data.email.lower(),
            role="member",
            password_hash=await hash_password(data.password.get_secret_value()),
        )
        return await self.repository.save(user)

    async def update(self, user_id: int, data: UserUpdate) -> User:
        user = await self.get(user_id)
        if user.role == "admin" and data.email and data.email.lower() != user.email:
            raise ProtectedAdmin
        if data.name is not None:
            user.name = data.name
        if data.email is not None:
            if data.email.lower() == ADMIN_EMAIL and user.email != ADMIN_EMAIL:
                raise EmailAlreadyExists
            user.email = data.email.lower()
        return await self.repository.save(user)

    async def delete(self, user_id: int) -> None:
        user = await self.get(user_id)
        if user.role == "admin":
            raise ProtectedAdmin
        await self.repository.delete(user)
