"""Authentication routes: registration, login, Google OAuth, demo sign-in, and profile."""

from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_oauth_state_token,
    hash_password,
    verify_oauth_state_token,
    verify_password,
)
from app.models.user import User
from app.schemas.auth import (
    GoogleAuthUrlResponse,
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services.activity_service import record_activity

router = APIRouter(prefix="/auth", tags=["Authentication"])

GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_ENDPOINT = "https://openidconnect.googleapis.com/v1/userinfo"


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_user(payload: UserRegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Register a new local user account and issue a JWT."""
    normalized_email = payload.email.lower().strip()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    settings = get_settings()
    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        auth_provider="local",
        ai_provider_preference=settings.DEFAULT_AI_PROVIDER,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    record_activity(
        db,
        user_id=user.id,
        event_type="auth",
        entity_type="user",
        entity_id=user.id,
        description="Registered new SmartMail AI account.",
    )

    token = create_access_token(subject=str(user.id))
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login_user(payload: UserLoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate an existing user with email and password."""
    normalized_email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == normalized_email).first()
    if not user or not user.hashed_password or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This user account is deactivated.",
        )

    record_activity(
        db,
        user_id=user.id,
        event_type="auth",
        entity_type="user",
        entity_id=user.id,
        description="Signed in with email and password.",
    )

    token = create_access_token(subject=str(user.id))
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/demo-login", response_model=TokenResponse)
def demo_login(db: Session = Depends(get_db)) -> TokenResponse:
    """Sign in to a safe local demo account when ENABLE_DEMO_MODE is enabled."""
    settings = get_settings()
    if not settings.ENABLE_DEMO_MODE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo mode is disabled in this environment.",
        )

    demo_email = "demo@smartmail.ai"
    user = db.query(User).filter(User.email == demo_email).first()
    if not user:
        user = User(
            email=demo_email,
            full_name="Alex Rivera (Demo)",
            hashed_password=hash_password("DemoPass123!"),
            auth_provider="local",
            ai_provider_preference=settings.DEFAULT_AI_PROVIDER,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    record_activity(
        db,
        user_id=user.id,
        event_type="auth",
        entity_type="user",
        entity_id=user.id,
        description="Signed in via safe local demo mode.",
    )

    token = create_access_token(subject=str(user.id))
    return TokenResponse(access_token=token, user=UserResponse.model_validate(user))


@router.get("/google/url", response_model=GoogleAuthUrlResponse)
def get_google_login_url() -> GoogleAuthUrlResponse:
    """Return Google OAuth 2.0 login consent URL or safe demo fallback indicator."""
    settings = get_settings()
    if not settings.has_google_oauth:
        return GoogleAuthUrlResponse(
            auth_url=None,
            mode="demo",
            message=(
                "Google OAuth credentials are not configured. "
                "Use Demo Sign-In or set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env."
            ),
        )

    state = create_oauth_state_token(purpose="google_login")
    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "prompt": "select_account",
        "state": state,
    }
    return GoogleAuthUrlResponse(
        auth_url=f"{GOOGLE_AUTH_ENDPOINT}?{urlencode(params)}",
        mode="oauth",
        message="Redirect user to Google OAuth consent screen.",
    )


@router.get("/google/callback")
def google_login_callback(
    code: str = Query(...),
    state: str = Query(...),
    response_format: str = Query(default="redirect", alias="format"),
    db: Session = Depends(get_db),
):
    """Handle Google OAuth callback, verify state, exchange code, and issue JWT."""
    settings = get_settings()
    if not settings.has_google_oauth:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google OAuth is not configured on the server.",
        )

    state_payload = verify_oauth_state_token(state, expected_purpose="google_login")
    if not state_payload:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OAuth state parameter.",
        )

    try:
        with httpx.Client(timeout=15.0) as client:
            token_resp = client.post(
                GOOGLE_TOKEN_ENDPOINT,
                data={
                    "code": code,
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                    "grant_type": "authorization_code",
                },
            )
            token_resp.raise_for_status()
            token_data = token_resp.json()

            userinfo_resp = client.get(
                GOOGLE_USERINFO_ENDPOINT,
                headers={"Authorization": f"Bearer {token_data['access_token']}"},
            )
            userinfo_resp.raise_for_status()
            profile = userinfo_resp.json()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to exchange Google OAuth code: {exc}",
        ) from exc

    email = (profile.get("email") or "").lower().strip()
    google_sub = profile.get("sub")
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google account did not return an email address.",
        )

    user = db.query(User).filter((User.google_sub == google_sub) | (User.email == email)).first()
    if not user:
        user = User(
            email=email,
            full_name=profile.get("name") or email.split("@")[0],
            auth_provider="google",
            google_sub=google_sub,
            ai_provider_preference=settings.DEFAULT_AI_PROVIDER,
        )
        db.add(user)
    else:
        if not user.google_sub and google_sub:
            user.google_sub = google_sub
        if profile.get("name") and not user.full_name:
            user.full_name = profile["name"]
    db.commit()
    db.refresh(user)

    record_activity(
        db,
        user_id=user.id,
        event_type="auth",
        entity_type="user",
        entity_id=user.id,
        description="Signed in via Google OAuth 2.0.",
    )

    jwt_token = create_access_token(subject=str(user.id))
    if response_format == "json":
        return TokenResponse(access_token=jwt_token, user=UserResponse.model_validate(user))

    redirect_target = f"{settings.FRONTEND_URL.rstrip('/')}/auth/callback?token={jwt_token}"
    return RedirectResponse(url=redirect_target, status_code=status.HTTP_302_FOUND)


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    """Return the authenticated user's profile."""
    return UserResponse.model_validate(current_user)
