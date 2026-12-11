"""Gmail API integration service with encrypted token storage and safe demo fallback."""

import base64
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from email.utils import parseaddr, parsedate_to_datetime
from typing import Optional
from urllib.parse import urlencode

import httpx
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import create_oauth_state_token, decrypt_token, encrypt_token
from app.models.email_metadata import EmailMetadata
from app.models.gmail_account import ConnectedGmailAccount
from app.models.user import User
from app.services.activity_service import record_activity
from app.services.demo_emails import get_demo_email_fixtures

GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.labels",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/userinfo.email",
]

GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_ENDPOINT = "https://openidconnect.googleapis.com/v1/userinfo"
GMAIL_API_BASE = "https://gmail.googleapis.com/gmail/v1/users/me"


def get_active_gmail_account(user_id: int, db: Session) -> Optional[ConnectedGmailAccount]:
    """Return the user's currently connected Gmail account, if any."""
    return (
        db.query(ConnectedGmailAccount)
        .filter(
            ConnectedGmailAccount.user_id == user_id,
            ConnectedGmailAccount.is_connected.is_(True),
        )
        .order_by(ConnectedGmailAccount.updated_at.desc())
        .first()
    )


def build_gmail_connect_url(user_id: int) -> tuple[Optional[str], str, str]:
    """Build Google OAuth consent URL with minimum necessary Gmail scopes."""
    settings = get_settings()
    if not settings.has_google_oauth:
        return (
            None,
            "demo",
            "Google OAuth credentials are not configured. Connect Demo Gmail or set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET.",
        )

    state = create_oauth_state_token(purpose="gmail_connect", user_id=user_id)
    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GMAIL_CONNECT_REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(GMAIL_SCOPES),
        "access_type": "offline",
        "prompt": "consent select_account",
        "include_granted_scopes": "true",
        "state": state,
    }
    return (
        f"{GOOGLE_AUTH_ENDPOINT}?{urlencode(params)}",
        "oauth",
        "Redirect user to authorize minimal Gmail access.",
    )


def exchange_gmail_code(code: str, user_id: int, db: Session) -> ConnectedGmailAccount:
    """Exchange OAuth code for tokens, encrypt them, and store the linked Gmail account."""
    settings = get_settings()
    try:
        with httpx.Client(timeout=15.0) as client:
            token_resp = client.post(
                GOOGLE_TOKEN_ENDPOINT,
                data={
                    "code": code,
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "redirect_uri": settings.GMAIL_CONNECT_REDIRECT_URI,
                    "grant_type": "authorization_code",
                },
            )
            token_resp.raise_for_status()
            tokens = token_resp.json()

            profile_resp = client.get(
                GOOGLE_USERINFO_ENDPOINT,
                headers={"Authorization": f"Bearer {tokens['access_token']}"},
            )
            profile_resp.raise_for_status()
            profile = profile_resp.json()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to connect Gmail OAuth: {exc}",
        ) from exc

    gmail_address = (profile.get("email") or "").lower().strip()
    if not gmail_address:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google did not return an email address for the connected account.",
        )

    expires_in = int(tokens.get("expires_in", 3600))
    expiry = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
    scopes = tokens.get("scope", " ".join(GMAIL_SCOPES)).split()

    account = (
        db.query(ConnectedGmailAccount)
        .filter(
            ConnectedGmailAccount.user_id == user_id,
            ConnectedGmailAccount.gmail_address == gmail_address,
        )
        .first()
    )
    if not account:
        account = ConnectedGmailAccount(
            user_id=user_id,
            gmail_address=gmail_address,
            scopes=scopes,
            is_demo=False,
            is_connected=True,
        )
        db.add(account)

    account.encrypted_access_token = encrypt_token(tokens["access_token"])
    if tokens.get("refresh_token"):
        account.encrypted_refresh_token = encrypt_token(tokens["refresh_token"])
    account.token_expiry = expiry
    account.scopes = scopes
    account.is_demo = False
    account.is_connected = True
    db.commit()
    db.refresh(account)

    record_activity(
        db,
        user_id=user_id,
        event_type="gmail_connected",
        entity_type="gmail_account",
        entity_id=account.id,
        description=f"Connected Gmail account {gmail_address}.",
    )
    return account


def connect_demo_gmail(user: User, db: Session) -> ConnectedGmailAccount:
    """Connect a safe simulated Gmail account for local testing without Google OAuth keys."""
    settings = get_settings()
    if not settings.ENABLE_DEMO_MODE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo mode is disabled in this environment.",
        )

    demo_address = user.email if user.email.endswith("@gmail.com") else f"{user.email.split('@')[0]}@gmail.com"
    account = (
        db.query(ConnectedGmailAccount)
        .filter(
            ConnectedGmailAccount.user_id == user.id,
            ConnectedGmailAccount.gmail_address == demo_address,
        )
        .first()
    )
    if not account:
        account = ConnectedGmailAccount(
            user_id=user.id,
            gmail_address=demo_address,
            encrypted_access_token=encrypt_token("demo-access-token"),
            encrypted_refresh_token=encrypt_token("demo-refresh-token"),
            token_expiry=datetime.now(timezone.utc) + timedelta(days=30),
            scopes=GMAIL_SCOPES,
            is_demo=True,
            is_connected=True,
        )
        db.add(account)
    else:
        account.is_demo = True
        account.is_connected = True
        account.scopes = GMAIL_SCOPES
        account.encrypted_access_token = encrypt_token("demo-access-token")
        account.encrypted_refresh_token = encrypt_token("demo-refresh-token")

    db.commit()
    db.refresh(account)

    record_activity(
        db,
        user_id=user.id,
        event_type="gmail_connected",
        entity_type="gmail_account",
        entity_id=account.id,
        description=f"Connected Demo Gmail sandbox ({demo_address}).",
    )
    return account


def _ensure_valid_access_token(account: ConnectedGmailAccount, db: Session) -> str:
    """Decrypt access token and refresh via Google OAuth if expired."""
    access_token = decrypt_token(account.encrypted_access_token)
    if account.is_demo:
        return access_token or "demo-access-token"

    now = datetime.now(timezone.utc)
    expiry = account.token_expiry
    if expiry and expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    if access_token and expiry and expiry > now + timedelta(minutes=2):
        return access_token

    refresh_token = decrypt_token(account.encrypted_refresh_token)
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Gmail OAuth token expired and no refresh token is available. Please reconnect Gmail.",
        )

    settings = get_settings()
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                GOOGLE_TOKEN_ENDPOINT,
                data={
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                },
            )
            resp.raise_for_status()
            refreshed = resp.json()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to refresh Gmail OAuth token: {exc}",
        ) from exc

    new_token = refreshed["access_token"]
    account.encrypted_access_token = encrypt_token(new_token)
    account.token_expiry = now + timedelta(seconds=int(refreshed.get("expires_in", 3600)))
    db.commit()
    return new_token


def _decode_base64url(data: str) -> str:
    if not data:
        return ""
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8", errors="replace")


def _extract_body_parts(payload: dict) -> tuple[str, Optional[str]]:
    """Recursively extract plain text and HTML bodies from a Gmail MIME payload."""
    mime_type = payload.get("mimeType", "")
    body_data = payload.get("body", {}).get("data", "")

    plain_text = ""
    html_text: Optional[str] = None

    if mime_type == "text/plain" and body_data:
        plain_text = _decode_base64url(body_data)
    elif mime_type == "text/html" and body_data:
        html_text = _decode_base64url(body_data)

    for part in payload.get("parts", []) or []:
        part_plain, part_html = _extract_body_parts(part)
        if part_plain and not plain_text:
            plain_text = part_plain
        if part_html and not html_text:
            html_text = part_html

    return plain_text, html_text


def _parse_headers(headers: list[dict]) -> dict[str, str]:
    return {h["name"].lower(): h["value"] for h in headers if "name" in h and "value" in h}


def _parse_email_date(raw_date: Optional[str], internal_ms: Optional[str]) -> datetime:
    if raw_date:
        try:
            dt = parsedate_to_datetime(raw_date)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except (TypeError, ValueError):
            pass
    if internal_ms:
        try:
            return datetime.fromtimestamp(int(internal_ms) / 1000.0, tz=timezone.utc)
        except (TypeError, ValueError):
            pass
    return datetime.now(timezone.utc)


def _fetch_real_gmail_messages(
    account: ConnectedGmailAccount, db: Session, max_results: int
) -> list[dict]:
    """Fetch recent message metadata from the Gmail REST API."""
    access_token = _ensure_valid_access_token(account, db)
    headers = {"Authorization": f"Bearer {access_token}"}

    try:
        with httpx.Client(timeout=20.0) as client:
            list_resp = client.get(
                f"{GMAIL_API_BASE}/messages",
                headers=headers,
                params={"maxResults": max_results, "labelIds": "INBOX"},
            )
            list_resp.raise_for_status()
            message_refs = list_resp.json().get("messages", [])

            results: list[dict] = []
            for ref in message_refs:
                msg_resp = client.get(
                    f"{GMAIL_API_BASE}/messages/{ref['id']}",
                    headers=headers,
                    params={
                        "format": "metadata",
                        "metadataHeaders": ["From", "To", "Subject", "Date"],
                    },
                )
                msg_resp.raise_for_status()
                msg = msg_resp.json()
                hdrs = _parse_headers(msg.get("payload", {}).get("headers", []))
                sender_name, sender_email = parseaddr(hdrs.get("from", ""))
                _, recipient_email = parseaddr(hdrs.get("to", ""))
                label_ids = msg.get("labelIds", [])

                results.append(
                    {
                        "gmail_message_id": msg["id"],
                        "thread_id": msg.get("threadId", msg["id"]),
                        "sender_name": sender_name or sender_email or "Unknown Sender",
                        "sender_email": sender_email or "unknown@gmail.com",
                        "recipient_email": recipient_email or account.gmail_address,
                        "subject": hdrs.get("subject") or "(No Subject)",
                        "snippet": msg.get("snippet", ""),
                        "received_at": _parse_email_date(hdrs.get("date"), msg.get("internalDate")),
                        "is_read": "UNREAD" not in label_ids,
                        "is_starred": "STARRED" in label_ids,
                        "labels": label_ids,
                    }
                )
            return results
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch emails from Gmail API: {exc}",
        ) from exc


def sync_emails_for_account(
    account: ConnectedGmailAccount, user: User, db: Session, max_results: int = 20
) -> tuple[int, int, list[EmailMetadata]]:
    """Sync messages into emails_metadata idempotently without storing full bodies."""
    if account.is_demo:
        raw_messages = get_demo_email_fixtures(account.gmail_address)[:max_results]
    else:
        raw_messages = _fetch_real_gmail_messages(account, db, max_results=max_results)

    new_emails: list[EmailMetadata] = []
    synced_count = 0

    for item in raw_messages:
        synced_count += 1
        existing = (
            db.query(EmailMetadata)
            .filter(
                EmailMetadata.gmail_account_id == account.id,
                EmailMetadata.gmail_message_id == item["gmail_message_id"],
            )
            .first()
        )
        if existing:
            existing.snippet = item["snippet"]
            existing.labels = item.get("labels", existing.labels)
            continue

        record = EmailMetadata(
            user_id=user.id,
            gmail_account_id=account.id,
            gmail_message_id=item["gmail_message_id"],
            thread_id=item["thread_id"],
            sender_name=item["sender_name"],
            sender_email=item["sender_email"],
            recipient_email=item["recipient_email"],
            subject=item["subject"],
            snippet=item["snippet"],
            received_at=item["received_at"],
            is_read=item["is_read"],
            is_starred=item.get("is_starred", False),
            labels=item.get("labels", ["INBOX"]),
        )
        db.add(record)
        new_emails.append(record)

    account.last_synced_at = datetime.now(timezone.utc)
    db.commit()
    for rec in new_emails:
        db.refresh(rec)

    record_activity(
        db,
        user_id=user.id,
        event_type="gmail_sync",
        entity_type="gmail_account",
        entity_id=account.id,
        description=f"Synced {synced_count} messages ({len(new_emails)} new) from {account.gmail_address}.",
        metadata={"synced_count": synced_count, "new_count": len(new_emails)},
    )
    return synced_count, len(new_emails), new_emails


def fetch_full_email_content(
    account: ConnectedGmailAccount, email_record: EmailMetadata, db: Session
) -> tuple[str, Optional[str], list[dict]]:
    """Fetch complete message body & thread on demand without persisting full bodies."""
    if account.is_demo:
        fixtures = get_demo_email_fixtures(account.gmail_address)
        match = next(
            (m for m in fixtures if m["gmail_message_id"] == email_record.gmail_message_id),
            None,
        )
        if not match:
            return email_record.snippet, None, []

        thread_msgs = match.get("thread_messages") or [
            {
                "message_id": match["gmail_message_id"],
                "sender_name": match["sender_name"],
                "sender_email": match["sender_email"],
                "recipient_email": match["recipient_email"],
                "sent_at": match["received_at"],
                "body_text": match["body_text"],
                "body_html": None,
            }
        ]
        return match["body_text"], None, thread_msgs

    access_token = _ensure_valid_access_token(account, db)
    headers = {"Authorization": f"Bearer {access_token}"}
    try:
        with httpx.Client(timeout=20.0) as client:
            thread_resp = client.get(
                f"{GMAIL_API_BASE}/threads/{email_record.thread_id}",
                headers=headers,
                params={"format": "full"},
            )
            thread_resp.raise_for_status()
            thread_data = thread_resp.json()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to load email thread from Gmail API: {exc}",
        ) from exc

    thread_messages: list[dict] = []
    primary_plain = email_record.snippet
    primary_html: Optional[str] = None

    for msg in thread_data.get("messages", []):
        hdrs = _parse_headers(msg.get("payload", {}).get("headers", []))
        sender_name, sender_email = parseaddr(hdrs.get("from", ""))
        _, recipient_email = parseaddr(hdrs.get("to", ""))
        plain, html = _extract_body_parts(msg.get("payload", {}))
        body_text = plain or msg.get("snippet", "")
        sent_at = _parse_email_date(hdrs.get("date"), msg.get("internalDate"))

        thread_messages.append(
            {
                "message_id": msg["id"],
                "sender_name": sender_name or sender_email or "Unknown",
                "sender_email": sender_email or "unknown@gmail.com",
                "recipient_email": recipient_email or account.gmail_address,
                "sent_at": sent_at,
                "body_text": body_text,
                "body_html": html,
            }
        )
        if msg["id"] == email_record.gmail_message_id:
            primary_plain = body_text
            primary_html = html

    return primary_plain, primary_html, thread_messages


def send_gmail_reply(
    account: ConnectedGmailAccount,
    to_email: str,
    subject: str,
    body: str,
    thread_id: str,
    db: Session,
) -> dict:
    """Send a confirmed reply through Gmail API (or simulate safely in demo mode)."""
    if account.is_demo:
        return {
            "id": f"demo-sent-{int(datetime.now(timezone.utc).timestamp())}",
            "threadId": thread_id,
            "mode": "demo",
        }

    access_token = _ensure_valid_access_token(account, db)
    mime_msg = MIMEText(body, "plain", "utf-8")
    mime_msg["To"] = to_email
    mime_msg["Subject"] = subject
    raw_bytes = base64.urlsafe_b64encode(mime_msg.as_bytes()).decode("utf-8")

    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                f"{GMAIL_API_BASE}/messages/send",
                headers={"Authorization": f"Bearer {access_token}"},
                json={"raw": raw_bytes, "threadId": thread_id},
            )
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to send email via Gmail API: {exc}",
        ) from exc


def disconnect_gmail_account(user: User, db: Session) -> bool:
    """Disconnect active Gmail account and wipe encrypted OAuth tokens."""
    accounts = (
        db.query(ConnectedGmailAccount)
        .filter(
            ConnectedGmailAccount.user_id == user.id,
            ConnectedGmailAccount.is_connected.is_(True),
        )
        .all()
    )
    if not accounts:
        return False

    for account in accounts:
        account.is_connected = False
        account.encrypted_access_token = None
        account.encrypted_refresh_token = None
        account.token_expiry = None

    db.commit()
    record_activity(
        db,
        user_id=user.id,
        event_type="gmail_disconnected",
        entity_type="user",
        entity_id=user.id,
        description="Disconnected Gmail account and purged encrypted OAuth tokens.",
    )
    return True
