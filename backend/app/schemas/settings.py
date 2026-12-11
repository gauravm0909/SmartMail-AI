"""Pydantic schemas for user settings and activity logs."""

from typing import Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.auth import NotificationPreferences, UserResponse

AIProviderChoice = Literal["gemini", "claude", "mock"]


class SettingsResponse(BaseModel):
    """Current user settings along with server AI/OAuth capability flags."""

    user: UserResponse
    gemini_configured: bool
    claude_configured: bool
    oauth_configured: bool
    demo_mode_enabled: bool


class SettingsUpdateRequest(BaseModel):
    """Update user profile, AI provider choice, or notification preferences."""

    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    ai_provider_preference: Optional[AIProviderChoice] = None
    notification_preferences: Optional[NotificationPreferences] = None
