"""Pydantic schemas for Gmail account connection, email metadata, and full email detail."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr


class CategoryResponse(BaseModel):
    """Email category metadata with UI styling tokens."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    color: str
    badge_bg: str
    badge_text: str
    description: str


class GmailAccountResponse(BaseModel):
    """Connected Gmail account summary (never exposes OAuth tokens)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    gmail_address: str
    scopes: list[str]
    is_demo: bool
    is_connected: bool
    last_synced_at: Optional[datetime] = None
    created_at: datetime


class GmailStatusResponse(BaseModel):
    """Connection status for the authenticated user."""

    connected: bool
    account: Optional[GmailAccountResponse] = None
    oauth_configured: bool
    demo_mode_enabled: bool


class GmailConnectUrlResponse(BaseModel):
    """Consent URL to link Gmail or demo-mode indicator."""

    auth_url: Optional[str] = None
    mode: Literal["oauth", "demo"]
    scopes: list[str]
    message: str


class SyncEmailsResponse(BaseModel):
    """Summary returned after syncing messages from Gmail."""

    synced_count: int
    new_count: int
    classified_count: int
    rules_triggered: int
    last_synced_at: datetime


class EmailMetadataResponse(BaseModel):
    """Inbox row view backed by emails_metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    gmail_message_id: str
    thread_id: str
    sender_name: str
    sender_email: str
    recipient_email: str
    subject: str
    snippet: str
    received_at: datetime
    is_read: bool
    is_starred: bool
    category: Optional[CategoryResponse] = None
    classification_confidence: Optional[float] = None
    classification_reason: Optional[str] = None
    ai_summary: Optional[dict] = None
    labels: list[str]


class EmailListResponse(BaseModel):
    """Paginated email metadata listing with unread count."""

    items: list[EmailMetadataResponse]
    total: int
    unread_count: int
    page: int
    page_size: int


class EmailThreadMessage(BaseModel):
    """On-demand message within a Gmail thread (fetched live, not stored)."""

    message_id: str
    sender_name: str
    sender_email: EmailStr | str
    recipient_email: str
    sent_at: datetime
    body_text: str
    body_html: Optional[str] = None


class EmailDetailResponse(EmailMetadataResponse):
    """Full email view combining persisted metadata with on-demand thread content."""

    body_text: str
    body_html: Optional[str] = None
    thread_messages: list[EmailThreadMessage] = []


class EmailUpdateRequest(BaseModel):
    """Update read/starred state or manual category override."""

    is_read: Optional[bool] = None
    is_starred: Optional[bool] = None
    category_name: Optional[str] = None
