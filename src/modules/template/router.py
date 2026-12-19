from typing import Annotated

from fastapi import APIRouter, Depends

from src.infrastructure.database.models import Role
from src.infrastructure.database.session import Session
from src.modules.auth.dependencies import require_admin

from .repository import TemplateRepository
from .schemas import TemplateResponse
from .service import TemplateService

router = APIRouter(prefix="/templates", tags=["Templates"], dependencies=[Depends(require_admin)])


def get_template_service(session: Session) -> TemplateService:
    return TemplateService(TemplateRepository(session))


Service = Annotated[TemplateService, Depends(get_template_service)]


@router.get("/{item_id}", response_model=TemplateResponse)
async def get_template(item_id: int, service: Service) -> Role:
    return await service.get(item_id)
