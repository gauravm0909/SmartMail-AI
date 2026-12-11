"""Gmail integration & email management REST endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import verify_oauth_state_token
from app.models.email_category import EmailCategory
from app.models.email_metadata import EmailMetadata
from app.models.user import User
from app.schemas.gmail import (
    CategoryResponse,
    EmailDetailResponse,
    EmailListResponse,
    EmailMetadataResponse,
    EmailThreadMessage,
    EmailUpdateRequest,
    GmailAccountResponse,
    GmailConnectUrlResponse,
    GmailStatusResponse,
    SyncEmailsResponse,
)
from app.services.ai_service import classify_unclassified_emails
from app.services.rules_engine import evaluate_rules_for_user
from app.services.gmail_service import (
    GMAIL_SCOPES,
    build_gmail_connect_url,
    connect_demo_gmail,
    disconnect_gmail_account,
    exchange_gmail_code,
    fetch_full_email_content,
    get_active_gmail_account,
    sync_emails_for_account,
)

router = APIRouter(prefix="/gmail", tags=["Gmail & Emails"])


@router.get("/status", response_model=GmailStatusResponse)
def get_gmail_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GmailStatusResponse:
    """Return whether the user currently has a linked Gmail account."""
    settings = get_settings()
    account = get_active_gmail_account(current_user.id, db)
    return GmailStatusResponse(
        connected=account is not None,
        account=GmailAccountResponse.model_validate(account) if account else None,
        oauth_configured=settings.has_google_oauth,
        demo_mode_enabled=settings.ENABLE_DEMO_MODE,
    )


@router.get("/connect-url", response_model=GmailConnectUrlResponse)
def get_gmail_connect_url(
    current_user: User = Depends(get_current_user),
) -> GmailConnectUrlResponse:
    """Generate a Google OAuth 2.0 consent URL with minimal Gmail scopes."""
    auth_url, mode, message = build_gmail_connect_url(current_user.id)
    return GmailConnectUrlResponse(
        auth_url=auth_url,
        mode=mode,
        scopes=GMAIL_SCOPES,
        message=message,
    )


@router.get("/callback")
def gmail_oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
    response_format: str = Query(default="redirect", alias="format"),
    db: Session = Depends(get_db),
):
    """Handle Google OAuth callback for linking a user's Gmail inbox."""
    settings = get_settings()
    if not settings.has_google_oauth:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google OAuth is not configured on the server.",
        )

    state_payload = verify_oauth_state_token(state, expected_purpose="gmail_connect")
    if not state_payload or "uid" not in state_payload:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired Gmail OAuth state parameter.",
        )

    user_id = int(state_payload["uid"])
    account = exchange_gmail_code(code=code, user_id=user_id, db=db)

    if response_format == "json":
        return GmailAccountResponse.model_validate(account)

    return RedirectResponse(
        url=f"{settings.FRONTEND_URL.rstrip('/')}/inbox?gmail_connected=true",
        status_code=status.HTTP_302_FOUND,
    )


@router.post("/connect-demo", response_model=GmailAccountResponse)
def connect_demo_account(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GmailAccountResponse:
    """Connect a safe simulated Gmail sandbox account and immediately sync sample emails."""
    account = connect_demo_gmail(current_user, db)
    sync_emails_for_account(account, current_user, db, max_results=20)
    classify_unclassified_emails(current_user, db)
    evaluate_rules_for_user(current_user, db)
    return GmailAccountResponse.model_validate(account)


@router.post("/sync", response_model=SyncEmailsResponse)
def sync_gmail_emails(
    max_results: int = Query(default=20, ge=1, le=50),
    auto_classify: bool = Query(default=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SyncEmailsResponse:
    """Sync latest emails from the connected Gmail account into metadata storage."""
    account = get_active_gmail_account(current_user.id, db)
    if not account:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No Gmail account connected. Connect Gmail or Demo Gmail first.",
        )

    synced_count, new_count, _ = sync_emails_for_account(
        account, current_user, db, max_results=max_results
    )
    classified_count = 0
    if auto_classify:
        classified_count, _ = classify_unclassified_emails(current_user, db)
    _, rules_triggered, _ = evaluate_rules_for_user(current_user, db)

    return SyncEmailsResponse(
        synced_count=synced_count,
        new_count=new_count,
        classified_count=classified_count,
        rules_triggered=rules_triggered,
        last_synced_at=account.last_synced_at,
    )


@router.get("/categories", response_model=list[CategoryResponse])
def list_categories(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CategoryResponse]:
    """List all email classification categories and their UI color tokens."""
    categories = db.query(EmailCategory).order_by(EmailCategory.id.asc()).all()
    return [CategoryResponse.model_validate(cat) for cat in categories]


@router.get("/emails", response_model=EmailListResponse)
def list_emails(
    search: Optional[str] = Query(default=None, max_length=200),
    category: Optional[str] = Query(default=None),
    is_read: Optional[bool] = Query(default=None),
    is_starred: Optional[bool] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmailListResponse:
    """Search, filter, and paginate synced email metadata for the authenticated user."""
    query = (
        db.query(EmailMetadata)
        .options(joinedload(EmailMetadata.category))
        .filter(EmailMetadata.user_id == current_user.id)
    )

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                EmailMetadata.subject.ilike(pattern),
                EmailMetadata.sender_name.ilike(pattern),
                EmailMetadata.sender_email.ilike(pattern),
                EmailMetadata.snippet.ilike(pattern),
            )
        )

    if category and category.strip().lower() != "all":
        cat_obj = (
            db.query(EmailCategory)
            .filter(EmailCategory.name.ilike(category.strip()))
            .first()
        )
        if cat_obj:
            query = query.filter(EmailMetadata.category_id == cat_obj.id)
        else:
            return EmailListResponse(
                items=[], total=0, unread_count=0, page=page, page_size=page_size
            )

    if is_read is not None:
        query = query.filter(EmailMetadata.is_read == is_read)

    if is_starred is not None:
        query = query.filter(EmailMetadata.is_starred == is_starred)

    total = query.count()
    unread_count = (
        db.query(EmailMetadata)
        .filter(EmailMetadata.user_id == current_user.id, EmailMetadata.is_read.is_(False))
        .count()
    )

    records = (
        query.order_by(EmailMetadata.received_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return EmailListResponse(
        items=[EmailMetadataResponse.model_validate(item) for item in records],
        total=total,
        unread_count=unread_count,
        page=page,
        page_size=page_size,
    )


@router.get("/emails/{email_id}", response_model=EmailDetailResponse)
def get_email_detail(
    email_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmailDetailResponse:
    """Fetch complete email body & thread on demand from Gmail without storing full body."""
    record = (
        db.query(EmailMetadata)
        .options(joinedload(EmailMetadata.category))
        .filter(EmailMetadata.id == email_id, EmailMetadata.user_id == current_user.id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email not found.")

    account = get_active_gmail_account(current_user.id, db) or record.gmail_account
    body_text, body_html, thread_msgs = fetch_full_email_content(account, record, db)

    if not record.is_read:
        record.is_read = True
        db.commit()
        db.refresh(record)

    base = EmailMetadataResponse.model_validate(record).model_dump()
    return EmailDetailResponse(
        **base,
        body_text=body_text,
        body_html=body_html,
        thread_messages=[EmailThreadMessage(**m) for m in thread_msgs],
    )


@router.patch("/emails/{email_id}", response_model=EmailMetadataResponse)
def update_email_metadata(
    email_id: int,
    payload: EmailUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmailMetadataResponse:
    """Update read/starred state or manually reassign an email's category."""
    record = (
        db.query(EmailMetadata)
        .options(joinedload(EmailMetadata.category))
        .filter(EmailMetadata.id == email_id, EmailMetadata.user_id == current_user.id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email not found.")

    if payload.is_read is not None:
        record.is_read = payload.is_read
    if payload.is_starred is not None:
        record.is_starred = payload.is_starred
    if payload.category_name is not None:
        cat = (
            db.query(EmailCategory)
            .filter(EmailCategory.name.ilike(payload.category_name.strip()))
            .first()
        )
        if not cat:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown category '{payload.category_name}'.",
            )
        record.category_id = cat.id
        record.classification_reason = "Manually assigned by user"

    db.commit()
    db.refresh(record)
    return EmailMetadataResponse.model_validate(record)


@router.delete("/disconnect")
def disconnect_gmail(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Disconnect the user's Gmail account and purge stored OAuth tokens."""
    disconnected = disconnect_gmail_account(current_user, db)
    if not disconnected:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active Gmail connection found.",
        )
    return {"disconnected": True, "message": "Gmail account disconnected securely."}
