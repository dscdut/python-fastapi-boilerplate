from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(50), ForeignKey("roles.name"), server_default="member")
    password_hash: Mapped[str | None]
    email: Mapped[str] = mapped_column(String(254), unique=True)
