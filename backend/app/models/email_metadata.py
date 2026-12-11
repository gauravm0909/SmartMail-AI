"""Email metadata ORM model (stores minimal metadata, avoiding full raw body persistence)."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.ai_draft import AIGeneratedDraft
    from app.models.email_category import EmailCategory
    from app.models.gmail_account import ConnectedGmailAccount
    from app.models.user import User


class EmailMetadata(Base):
    """Stores Gmail message metadata, AI classification, and structured AI summary."""

    __tablename__ = "emails_metadata"
    __table_args__ = (
        UniqueConstraint("gmail_account_id", "gmail_message_id", name="uq_account_gmail_msg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    gmail_account_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("connected_gmail_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    gmail_message_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    thread_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    sender_name: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    sender_email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    recipient_email: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    subject: Mapped[str] = mapped_column(String(500), default="(No Subject)", nullable=False)
    snippet: Mapped[str] = mapped_column(Text, default="", nullable=False)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), index=True, nullable=False
    )
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_starred: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    category_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("email_categories.id", ondelete="SET NULL"), index=True, nullable=True
    )
    classification_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    classification_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    ai_summary: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    labels: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user: Mapped["User"] = relationship(back_populates="emails")
    gmail_account: Mapped["ConnectedGmailAccount"] = relationship(back_populates="emails")
    category: Mapped[Optional["EmailCategory"]] = relationship(back_populates="emails")
    drafts: Mapped[List["AIGeneratedDraft"]] = relationship(
        back_populates="email", cascade="all, delete-orphan"
    )
