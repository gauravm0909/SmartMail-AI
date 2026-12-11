"""Pydantic schemas for analytics dashboard metrics and charts."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class CategoryCount(BaseModel):
    """Distribution count for one email category."""

    category: str
    count: int
    color: str


class WeeklyActivityPoint(BaseModel):
    """Daily activity metrics for the 7-day interactive trend chart."""

    date: str
    label: str
    received: int
    categorized: int
    drafts: int


class ActivityLogResponse(BaseModel):
    """Audit log entry for recent dashboard activity."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    event_type: str
    entity_type: Optional[str] = None
    entity_id: Optional[int] = None
    description: str
    metadata_json: dict
    created_at: datetime


class AnalyticsOverviewResponse(BaseModel):
    """Aggregated KPIs, category distribution, weekly chart, and recent logs."""

    total_emails: int
    important_emails: int
    unread_emails: int
    categorized_emails: int
    ai_drafts_count: int
    sent_drafts_count: int
    active_rules_count: int
    category_breakdown: list[CategoryCount]
    weekly_activity: list[WeeklyActivityPoint]
    recent_activity: list[ActivityLogResponse]
