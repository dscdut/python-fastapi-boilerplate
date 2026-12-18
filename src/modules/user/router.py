from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from src.infrastructure.database.models import User
from src.infrastructure.database.session import Session
from src.modules.auth.dependencies import require_admin

from .repository import UserRepository
from .schemas import UserCreate, UserResponse, UserUpdate
from .service import UserService

router = APIRouter(prefix="/users", tags=["Users"], dependencies=[Depends(require_admin)])


def get_user_service(session: Session) -> UserService:
    return UserService(UserRepository(session))


Service = Annotated[UserService, Depends(get_user_service)]


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(data: UserCreate, service: Service) -> User:
    return await service.create(data)


@router.get("", response_model=list[UserResponse])
async def list_users(
    service: Service,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[User]:
    return await service.list(offset, limit)


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(user_id: int, service: Service) -> User:
    return await service.get(user_id)


@router.patch("/{user_id}", response_model=UserResponse)
async def update_user(user_id: int, data: UserUpdate, service: Service) -> User:
    return await service.update(user_id, data)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(user_id: int, service: Service) -> None:
    await service.delete(user_id)
