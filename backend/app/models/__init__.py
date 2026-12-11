"""Export all ORM models for SQLAlchemy metadata and Alembic discovery."""

from app.models.activity_log import ActivityLog
from app.models.ai_draft import AIGeneratedDraft
from app.models.automation_rule import AutomationRule
from app.models.email_category import EmailCategory
from app.models.email_metadata import EmailMetadata
from app.models.gmail_account import ConnectedGmailAccount
from app.models.user import User

__all__ = [
    "User",
    "ConnectedGmailAccount",
    "EmailCategory",
    "EmailMetadata",
    "AutomationRule",
    "AIGeneratedDraft",
    "ActivityLog",
]
