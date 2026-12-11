"""AI endpoints for classification, summarization, draft editing, and confirmed sending."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.ai_draft import AIGeneratedDraft
from app.models.email_metadata import EmailMetadata
from app.models.user import User
from app.schemas.ai import (
    ClassifyBatchResponse,
    ClassifyEmailResponse,
    DraftResponse,
    DraftUpdateRequest,
    EmailSummaryResponse,
    GenerateReplyRequest,
    SendDraftRequest,
)
from app.schemas.gmail import CategoryResponse
from app.services.ai_service import (
    classify_email_record,
    classify_unclassified_emails,
    confirm_and_send_draft,
    generate_reply_draft,
    summarize_email_record,
)

router = APIRouter(prefix="/ai", tags=["AI Intelligence & Replies"])


def _get_user_email(email_id: int, user_id: int, db: Session) -> EmailMetadata:
    record = (
        db.query(EmailMetadata)
        .options(joinedload(EmailMetadata.category))
        .filter(EmailMetadata.id == email_id, EmailMetadata.user_id == user_id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email not found.")
    return record


def _get_user_draft(draft_id: int, user_id: int, db: Session) -> AIGeneratedDraft:
    draft = (
        db.query(AIGeneratedDraft)
        .options(joinedload(AIGeneratedDraft.email))
        .filter(AIGeneratedDraft.id == draft_id, AIGeneratedDraft.user_id == user_id)
        .first()
    )
    if not draft:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found.")
    return draft


@router.post("/classify/{email_id}", response_model=ClassifyEmailResponse)
def classify_single_email(
    email_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClassifyEmailResponse:
    """Classify a specific email into one of the 7 SmartMail AI categories."""
    record = _get_user_email(email_id, current_user.id, db)
    updated, provider_used = classify_email_record(record, current_user, db)
    return ClassifyEmailResponse(
        email_id=updated.id,
        category=CategoryResponse.model_validate(updated.category),
        confidence=updated.classification_confidence or 0.85,
        reason=updated.classification_reason or "Classified by AI.",
        provider_used=provider_used,
    )


@router.post("/classify-all", response_model=ClassifyBatchResponse)
def classify_all_unclassified(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClassifyBatchResponse:
    """Classify all unclassified emails for the current user."""
    count, provider_used = classify_unclassified_emails(current_user, db)
    return ClassifyBatchResponse(classified_count=count, provider_used=provider_used)


@router.post("/summarize/{email_id}", response_model=EmailSummaryResponse)
def summarize_email(
    email_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmailSummaryResponse:
    """Summarize an email thread and extract action items, deadlines, and dates."""
    record = _get_user_email(email_id, current_user.id, db)
    summary_data, provider_used = summarize_email_record(record, current_user, db)
    return EmailSummaryResponse(
        email_id=record.id,
        summary=summary_data["summary"],
        key_points=summary_data["key_points"],
        action_items=summary_data["action_items"],
        deadlines=summary_data["deadlines"],
        important_dates=summary_data["important_dates"],
        provider_used=provider_used,
    )


@router.post("/reply/{email_id}", response_model=DraftResponse, status_code=status.HTTP_201_CREATED)
def generate_email_reply(
    email_id: int,
    payload: GenerateReplyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DraftResponse:
    """Generate an editable AI reply draft (never sends automatically)."""
    record = _get_user_email(email_id, current_user.id, db)
    draft = generate_reply_draft(
        email_record=record,
        tone=payload.tone,
        instructions=payload.instructions,
        user=current_user,
        db=db,
    )
    return DraftResponse.model_validate(draft)


@router.get("/drafts", response_model=list[DraftResponse])
def list_drafts(
    email_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DraftResponse]:
    """List AI-generated reply drafts for the current user."""
    query = db.query(AIGeneratedDraft).filter(AIGeneratedDraft.user_id == current_user.id)
    if email_id is not None:
        query = query.filter(AIGeneratedDraft.email_id == email_id)
    if status_filter:
        query = query.filter(AIGeneratedDraft.status == status_filter)
    drafts = query.order_by(AIGeneratedDraft.updated_at.desc()).all()
    return [DraftResponse.model_validate(d) for d in drafts]


@router.patch("/drafts/{draft_id}", response_model=DraftResponse)
def update_draft(
    draft_id: int,
    payload: DraftUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DraftResponse:
    """Edit an AI-generated reply draft prior to previewing and sending."""
    draft = _get_user_draft(draft_id, current_user.id, db)
    if draft.status == "sent":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Sent drafts cannot be edited.",
        )

    if payload.subject is not None:
        draft.subject = payload.subject.strip()
    if payload.body is not None:
        draft.body = payload.body.strip()
    if payload.tone is not None:
        draft.tone = payload.tone
    draft.status = "edited"
    db.commit()
    db.refresh(draft)
    return DraftResponse.model_validate(draft)


@router.post("/drafts/{draft_id}/send", response_model=DraftResponse)
def send_draft(
    draft_id: int,
    payload: SendDraftRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DraftResponse:
    """Send an AI-generated draft ONLY after explicit user confirmation."""
    draft = _get_user_draft(draft_id, current_user.id, db)
    sent_draft = confirm_and_send_draft(
        draft=draft,
        confirmed=payload.confirmed,
        subject_override=payload.subject,
        body_override=payload.body,
        user=current_user,
        db=db,
    )
    return DraftResponse.model_validate(sent_draft)


@router.delete("/drafts/{draft_id}")
def discard_draft(
    draft_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Discard an unsent AI-generated draft."""
    draft = _get_user_draft(draft_id, current_user.id, db)
    if draft.status == "sent":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Sent drafts cannot be discarded.",
        )
    draft.status = "discarded"
    db.commit()
    return {"discarded": True, "id": draft.id}
