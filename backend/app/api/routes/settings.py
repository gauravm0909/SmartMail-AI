"""User settings and audit activity log endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.models.activity_log import ActivityLog
from app.models.user import User
from app.schemas.analytics import ActivityLogResponse
from app.schemas.auth import UserResponse
from app.schemas.settings import SettingsResponse, SettingsUpdateRequest
from app.services.activity_service import record_activity

router = APIRouter(prefix="/settings", tags=["Settings"])


@router.get("", response_model=SettingsResponse)
def get_user_settings(
    current_user: User = Depends(get_current_user),
) -> SettingsResponse:
    """Return current user settings and server AI/OAuth capability status."""
    settings = get_settings()
    return SettingsResponse(
        user=UserResponse.model_validate(current_user),
        gemini_configured=settings.has_gemini_key,
        claude_configured=settings.has_anthropic_key,
        oauth_configured=settings.has_google_oauth,
        demo_mode_enabled=settings.ENABLE_DEMO_MODE,
    )


@router.patch("", response_model=SettingsResponse)
def update_user_settings(
    payload: SettingsUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SettingsResponse:
    """Update user's AI provider preference, notifications, or display name."""
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.ai_provider_preference is not None:
        current_user.ai_provider_preference = payload.ai_provider_preference
    if payload.notification_preferences is not None:
        current_user.notification_preferences = payload.notification_preferences.model_dump()

    db.commit()
    db.refresh(current_user)

    record_activity(
        db,
        user_id=current_user.id,
        event_type="settings_updated",
        entity_type="user",
        entity_id=current_user.id,
        description=f"Updated settings (AI provider: {current_user.ai_provider_preference}).",
    )

    settings = get_settings()
    return SettingsResponse(
        user=UserResponse.model_validate(current_user),
        gemini_configured=settings.has_gemini_key,
        claude_configured=settings.has_anthropic_key,
        oauth_configured=settings.has_google_oauth,
        demo_mode_enabled=settings.ENABLE_DEMO_MODE,
    )


@router.get("/activity-logs", response_model=list[ActivityLogResponse])
def list_activity_logs(
    limit: int = Query(default=30, ge=1, le=100),
    event_type: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ActivityLogResponse]:
    """Return transparent audit log entries for the authenticated user."""
    query = db.query(ActivityLog).filter(ActivityLog.user_id == current_user.id)
    if event_type:
        query = query.filter(ActivityLog.event_type == event_type)
    logs = query.order_by(ActivityLog.created_at.desc()).limit(limit).all()
    return [ActivityLogResponse.model_validate(item) for item in logs]
