from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.models import Role


class TemplateRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, item_id: int) -> Role | None:
        # Replace Role with the new module's ORM model.
        return await self.session.get(Role, item_id)
