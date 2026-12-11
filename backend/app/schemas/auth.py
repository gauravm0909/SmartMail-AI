"""Pydantic schemas for authentication and user identity."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserRegisterRequest(BaseModel):
    """Payload to register a new local user account."""

    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)


class UserLoginRequest(BaseModel):
    """Payload for email/password sign-in."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class NotificationPreferences(BaseModel):
    """User notification configuration."""

    email_alerts: bool = True
    urgent_digest: bool = True
    rule_notifications: bool = True
    draft_ready: bool = True


class UserResponse(BaseModel):
    """Public user profile returned to the frontend (never exposes password hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    auth_provider: str
    ai_provider_preference: str
    notification_preferences: dict
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    """JWT bearer token response paired with the authenticated user."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class GoogleAuthUrlResponse(BaseModel):
    """Response containing Google OAuth consent URL or safe demo mode indicator."""

    auth_url: Optional[str] = None
    mode: Literal["oauth", "demo"]
    message: str
