"""User ORM model."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import JSON, Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.activity_log import ActivityLog
    from app.models.ai_draft import AIGeneratedDraft
    from app.models.automation_rule import AutomationRule
    from app.models.email_metadata import EmailMetadata
    from app.models.gmail_account import ConnectedGmailAccount


def default_notification_preferences() -> dict:
    return {
        "email_alerts": True,
        "urgent_digest": True,
        "rule_notifications": True,
        "draft_ready": True,
    }


class User(Base):
    """Registered SmartMail AI user account."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    hashed_password: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    auth_provider: Mapped[str] = mapped_column(String(32), default="local", nullable=False)
    google_sub: Mapped[Optional[str]] = mapped_column(String(255), unique=True, nullable=True)
    ai_provider_preference: Mapped[str] = mapped_column(String(32), default="gemini", nullable=False)
    notification_preferences: Mapped[dict] = mapped_column(
        JSON, default=default_notification_preferences, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    gmail_accounts: Mapped[List["ConnectedGmailAccount"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    emails: Mapped[List["EmailMetadata"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    automation_rules: Mapped[List["AutomationRule"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    drafts: Mapped[List["AIGeneratedDraft"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    activity_logs: Mapped[List["ActivityLog"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
