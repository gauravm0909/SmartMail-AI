"""Unit tests for password hashing, JWT, Fernet encryption, and ORM models."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.seed import DEFAULT_CATEGORIES, seed_default_categories
from app.core.security import (
    create_access_token,
    create_oauth_state_token,
    decode_access_token,
    decrypt_token,
    encrypt_token,
    hash_password,
    verify_oauth_state_token,
    verify_password,
)
from app.models import (
    ActivityLog,
    AIGeneratedDraft,
    AutomationRule,
    ConnectedGmailAccount,
    EmailCategory,
    EmailMetadata,
    User,
)


def test_password_hashing_and_verification() -> None:
    hashed = hash_password("StrongPass!123")
    assert hashed != "StrongPass!123"
    assert verify_password("StrongPass!123", hashed) is True
    assert verify_password("WrongPass", hashed) is False


def test_jwt_access_token_roundtrip_and_expiry() -> None:
    token = create_access_token(subject="42")
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == "42"
    assert payload["type"] == "access"

    expired = create_access_token(subject="42", expires_delta=timedelta(seconds=-5))
    assert decode_access_token(expired) is None
    assert decode_access_token("not.a.jwt") is None


def test_oauth_state_token_validation() -> None:
    state = create_oauth_state_token(purpose="gmail_connect", user_id=7)
    decoded = verify_oauth_state_token(state, expected_purpose="gmail_connect")
    assert decoded is not None
    assert decoded["uid"] == 7
    assert verify_oauth_state_token(state, expected_purpose="google_login") is None


def test_fernet_token_encryption_roundtrip() -> None:
    raw = "ya29.a0AfH6SMBx-secret-oauth-token"
    encrypted = encrypt_token(raw)
    assert encrypted is not None
    assert encrypted != raw
    assert decrypt_token(encrypted) == raw
    assert decrypt_token("tampered-ciphertext") is None


def test_seed_default_categories_idempotent(db_session) -> None:
    cats = db_session.query(EmailCategory).all()
    assert len(cats) == len(DEFAULT_CATEGORIES)
    cats_again = seed_default_categories(db_session)
    assert len(cats_again) == len(DEFAULT_CATEGORIES)


def test_all_seven_models_and_relationships(db_session) -> None:
    user = User(
        email="alice@example.com",
        full_name="Alice Engineer",
        hashed_password=hash_password("Secret123!"),
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    account = ConnectedGmailAccount(
        user_id=user.id,
        gmail_address="alice@gmail.com",
        encrypted_access_token=encrypt_token("access-123"),
        encrypted_refresh_token=encrypt_token("refresh-456"),
        scopes=["https://www.googleapis.com/auth/gmail.readonly"],
        is_demo=True,
    )
    db_session.add(account)
    db_session.commit()
    db_session.refresh(account)

    urgent_cat = db_session.query(EmailCategory).filter_by(name="Urgent").one()
    email = EmailMetadata(
        user_id=user.id,
        gmail_account_id=account.id,
        gmail_message_id="msg-001",
        thread_id="thr-001",
        sender_name="CTO",
        sender_email="cto@company.com",
        recipient_email="alice@gmail.com",
        subject="Prod incident deadline today",
        snippet="Please review the hotfix before 5 PM.",
        received_at=datetime.now(timezone.utc),
        is_read=False,
        category_id=urgent_cat.id,
        classification_confidence=0.96,
        ai_summary={"summary": "Urgent hotfix review", "action_items": ["Review PR"]},
        labels=["INBOX", "URGENT"],
    )
    db_session.add(email)
    db_session.commit()
    db_session.refresh(email)

    draft = AIGeneratedDraft(
        user_id=user.id,
        email_id=email.id,
        tone="professional",
        subject="Re: Prod incident deadline today",
        body="Hi, I am reviewing the hotfix now.",
        status="draft",
    )
    rule = AutomationRule(
        user_id=user.id,
        name="Flag Urgent CTO Emails",
        condition_type="sender_contains",
        condition_value="cto@",
        action_type="assign_category",
        action_value="Urgent",
    )
    log = ActivityLog(
        user_id=user.id,
        event_type="ai_classify",
        entity_type="email",
        entity_id=email.id,
        description="Classified email as Urgent",
        metadata_json={"confidence": 0.96},
    )
    db_session.add_all([draft, rule, log])
    db_session.commit()

    assert len(user.gmail_accounts) == 1
    assert len(user.emails) == 1
    assert email.category.name == "Urgent"
    assert len(email.drafts) == 1
    assert len(user.automation_rules) == 1
    assert len(user.activity_logs) == 1

    # Unique constraint on (gmail_account_id, gmail_message_id)
    dup = EmailMetadata(
        user_id=user.id,
        gmail_account_id=account.id,
        gmail_message_id="msg-001",
        thread_id="thr-001",
        sender_email="cto@company.com",
        subject="Duplicate",
        received_at=datetime.now(timezone.utc),
    )
    db_session.add(dup)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
