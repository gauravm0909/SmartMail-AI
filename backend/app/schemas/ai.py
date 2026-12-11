"""Pydantic schemas for AI email classification, summarization, and reply drafts."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.gmail import CategoryResponse

ReplyTone = Literal["professional", "friendly", "formal"]


class ClassifyEmailResponse(BaseModel):
    """Result of AI classification for a single email."""

    email_id: int
    category: CategoryResponse
    confidence: float
    reason: str
    provider_used: str


class ClassifyBatchResponse(BaseModel):
    """Result of classifying multiple unclassified emails."""

    classified_count: int
    provider_used: str


class EmailSummaryResponse(BaseModel):
    """Structured AI summary with extracted action items, deadlines, and dates."""

    email_id: int
    summary: str
    key_points: list[str]
    action_items: list[str]
    deadlines: list[str]
    important_dates: list[str]
    provider_used: str


class GenerateReplyRequest(BaseModel):
    """Parameters for generating an editable AI reply draft."""

    tone: ReplyTone = "professional"
    instructions: Optional[str] = Field(default=None, max_length=500)


class DraftUpdateRequest(BaseModel):
    """Edit subject or body of an existing AI-generated draft."""

    subject: Optional[str] = Field(default=None, min_length=1, max_length=500)
    body: Optional[str] = Field(default=None, min_length=1)
    tone: Optional[ReplyTone] = None


class SendDraftRequest(BaseModel):
    """Explicit user confirmation payload required before dispatching any email."""

    confirmed: bool = False
    subject: Optional[str] = Field(default=None, min_length=1, max_length=500)
    body: Optional[str] = Field(default=None, min_length=1)


class DraftResponse(BaseModel):
    """AI-generated reply draft representation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email_id: int
    tone: str
    subject: str
    body: str
    ai_provider: str
    status: str
    sent_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
