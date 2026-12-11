"""Email category ORM model."""

from typing import TYPE_CHECKING, List

from sqlalchemy import Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.email_metadata import EmailMetadata


class EmailCategory(Base):
    """Canonical email classification category with UI color metadata."""

    __tablename__ = "email_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    color: Mapped[str] = mapped_column(String(32), nullable=False)
    badge_bg: Mapped[str] = mapped_column(String(64), nullable=False)
    badge_text: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    is_system: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    emails: Mapped[List["EmailMetadata"]] = relationship(back_populates="category")
