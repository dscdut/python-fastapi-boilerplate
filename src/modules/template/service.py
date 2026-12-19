from src.infrastructure.database.models import Role

from .repository import TemplateRepository


class TemplateNotFound(Exception):
    pass


class TemplateService:
    def __init__(self, repository: TemplateRepository):
        self.repository = repository

    async def get(self, item_id: int) -> Role:
        item = await self.repository.get(item_id)
        if item is None:
            raise TemplateNotFound
        return item
