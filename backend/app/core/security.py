"""Security utilities: password hashing, JWT tokens, OAuth state, and Fernet encryption."""

import base64
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import bcrypt
import jwt
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    if not hashed_password:
        return False
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


def create_access_token(subject: str, expires_delta: Optional[timedelta] = None) -> str:
    """Create a signed JWT access token for an authenticated user."""
    settings = get_settings()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload = {
        "sub": str(subject),
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": "access",
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> Optional[dict[str, Any]]:
    """Decode and validate a JWT access token; return None if invalid or expired."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        if payload.get("type") != "access":
            return None
        return payload
    except jwt.PyJWTError:
        return None


def create_oauth_state_token(purpose: str, user_id: Optional[int] = None) -> str:
    """Create a short-lived signed state token to prevent CSRF during Google OAuth."""
    settings = get_settings()
    payload: dict[str, Any] = {
        "purpose": purpose,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
        "type": "oauth_state",
    }
    if user_id is not None:
        payload["uid"] = user_id
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def verify_oauth_state_token(state: str, expected_purpose: str) -> Optional[dict[str, Any]]:
    """Verify a signed Google OAuth state parameter."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            state,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        if payload.get("type") != "oauth_state" or payload.get("purpose") != expected_purpose:
            return None
        return payload
    except jwt.PyJWTError:
        return None


def _get_fernet() -> Fernet:
    """Build a Fernet instance from ENCRYPTION_KEY or derive a dev key from JWT_SECRET_KEY."""
    settings = get_settings()
    if settings.ENCRYPTION_KEY.strip():
        key_bytes = settings.ENCRYPTION_KEY.strip().encode("utf-8")
        return Fernet(key_bytes)

    if settings.APP_ENV == "production":
        raise ValueError("ENCRYPTION_KEY must be configured in production.")

    digest = hashlib.sha256(settings.JWT_SECRET_KEY.encode("utf-8")).digest()
    derived_key = base64.urlsafe_b64encode(digest)
    return Fernet(derived_key)


def encrypt_token(plain_token: Optional[str]) -> Optional[str]:
    """Encrypt an OAuth token before saving to the database."""
    if not plain_token:
        return None
    fernet = _get_fernet()
    return fernet.encrypt(plain_token.encode("utf-8")).decode("utf-8")


def decrypt_token(encrypted_token: Optional[str]) -> Optional[str]:
    """Decrypt a stored OAuth token for server-side Gmail API requests."""
    if not encrypted_token:
        return None
    fernet = _get_fernet()
    try:
        return fernet.decrypt(encrypted_token.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return None
