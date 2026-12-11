"""Tests for Gmail OAuth connection, syncing, search/filter, on-demand viewing, and disconnect."""

import base64
from unittest.mock import MagicMock, patch

from app.core.config import get_settings
from app.core.security import create_oauth_state_token, decrypt_token
from app.models.gmail_account import ConnectedGmailAccount


def _auth_headers(client, email: str = "inboxuser@example.com") -> tuple[dict[str, str], int]:
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Inbox User", "password": "Password123!"},
    )
    assert resp.status_code == 201
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]["id"]


def test_demo_gmail_connect_sync_search_view_and_disconnect(client, db_session) -> None:
    headers, user_id = _auth_headers(client)

    # Initially disconnected
    status_resp = client.get("/api/v1/gmail/status", headers=headers)
    assert status_resp.status_code == 200
    assert status_resp.json()["connected"] is False

    # Connect demo Gmail (auto-syncs 10 sample messages)
    connect_resp = client.post("/api/v1/gmail/connect-demo", headers=headers)
    assert connect_resp.status_code == 200
    assert connect_resp.json()["is_demo"] is True

    # Re-sync is idempotent (0 new emails)
    sync_resp = client.post("/api/v1/gmail/sync", headers=headers)
    assert sync_resp.status_code == 200
    assert sync_resp.json()["synced_count"] == 10
    assert sync_resp.json()["new_count"] == 0

    # Search emails
    search_resp = client.get("/api/v1/gmail/emails?search=latency", headers=headers)
    assert search_resp.status_code == 200
    items = search_resp.json()["items"]
    assert len(items) == 1
    assert "Latency Spike" in items[0]["subject"]
    email_id = items[0]["id"]
    assert items[0]["is_read"] is False

    # View full email detail on demand (fetches thread + marks read)
    detail_resp = client.get(f"/api/v1/gmail/emails/{email_id}", headers=headers)
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert "EU-West API gateway" in detail["body_text"]
    assert len(detail["thread_messages"]) == 2
    assert detail["is_read"] is True

    # Filter unread emails & update category
    patch_resp = client.patch(
        f"/api/v1/gmail/emails/{email_id}",
        headers=headers,
        json={"category_name": "Urgent", "is_starred": True},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["category"]["name"] == "Urgent"

    cat_filter = client.get("/api/v1/gmail/emails?category=Urgent", headers=headers)
    assert cat_filter.status_code == 200
    assert cat_filter.json()["total"] == 1

    # Disconnect wipes encrypted tokens
    disc_resp = client.delete("/api/v1/gmail/disconnect", headers=headers)
    assert disc_resp.status_code == 200
    account = db_session.query(ConnectedGmailAccount).filter_by(user_id=user_id).first()
    assert account is not None
    assert account.is_connected is False
    assert account.encrypted_access_token is None
    assert account.encrypted_refresh_token is None


def test_real_gmail_oauth_callback_and_api_sync(client, db_session, monkeypatch) -> None:
    headers, user_id = _auth_headers(client, email="realgmail@example.com")

    monkeypatch.setenv("GOOGLE_CLIENT_ID", "gmail-client-id")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "gmail-client-secret")
    get_settings.cache_clear()

    try:
        url_resp = client.get("/api/v1/gmail/connect-url", headers=headers)
        assert url_resp.status_code == 200
        assert url_resp.json()["mode"] == "oauth"
        assert "gmail.readonly" in url_resp.json()["auth_url"]

        state = create_oauth_state_token(purpose="gmail_connect", user_id=user_id)

        token_resp = MagicMock()
        token_resp.json.return_value = {
            "access_token": "real-access-tok",
            "refresh_token": "real-refresh-tok",
            "expires_in": 3600,
            "scope": "https://www.googleapis.com/auth/gmail.readonly",
        }
        token_resp.raise_for_status.return_value = None

        profile_resp = MagicMock()
        profile_resp.json.return_value = {"email": "realuser@gmail.com"}
        profile_resp.raise_for_status.return_value = None

        mock_oauth_client = MagicMock()
        mock_oauth_client.__enter__.return_value = mock_oauth_client
        mock_oauth_client.post.return_value = token_resp
        mock_oauth_client.get.return_value = profile_resp

        with patch("app.services.gmail_service.httpx.Client", return_value=mock_oauth_client):
            cb = client.get(f"/api/v1/gmail/callback?code=code-xyz&state={state}&format=json")
        assert cb.status_code == 200
        assert cb.json()["gmail_address"] == "realuser@gmail.com"
        assert cb.json()["is_demo"] is False

        # Verify tokens were stored encrypted at rest
        acc = db_session.query(ConnectedGmailAccount).filter_by(user_id=user_id).one()
        assert acc.encrypted_access_token != "real-access-tok"
        assert decrypt_token(acc.encrypted_access_token) == "real-access-tok"

        # Mock Gmail REST API messages list + metadata + thread full fetch
        list_resp = MagicMock()
        list_resp.json.return_value = {"messages": [{"id": "g-msg-1", "threadId": "g-thr-1"}]}
        list_resp.raise_for_status.return_value = None

        meta_resp = MagicMock()
        meta_resp.json.return_value = {
            "id": "g-msg-1",
            "threadId": "g-thr-1",
            "labelIds": ["INBOX", "UNREAD"],
            "snippet": "Hello from real Gmail",
            "internalDate": "1765350000000",
            "payload": {
                "headers": [
                    {"name": "From", "value": "Boss <boss@corp.com>"},
                    {"name": "To", "value": "realuser@gmail.com"},
                    {"name": "Subject", "value": "Quarterly Review"},
                    {"name": "Date", "value": "Thu, 10 Dec 2026 10:00:00 +0000"},
                ]
            },
        }
        meta_resp.raise_for_status.return_value = None

        encoded_body = base64.urlsafe_b64encode(b"Full body content from Gmail!").decode("utf-8")
        thread_resp = MagicMock()
        thread_resp.json.return_value = {
            "messages": [
                {
                    "id": "g-msg-1",
                    "internalDate": "1765350000000",
                    "payload": {
                        "mimeType": "text/plain",
                        "body": {"data": encoded_body},
                        "headers": [
                            {"name": "From", "value": "Boss <boss@corp.com>"},
                            {"name": "To", "value": "realuser@gmail.com"},
                        ],
                    },
                }
            ]
        }
        thread_resp.raise_for_status.return_value = None

        mock_api_client = MagicMock()
        mock_api_client.__enter__.return_value = mock_api_client
        mock_api_client.get.side_effect = [list_resp, meta_resp, thread_resp]

        with patch("app.services.gmail_service.httpx.Client", return_value=mock_api_client):
            sync_out = client.post("/api/v1/gmail/sync", headers=headers)
            assert sync_out.status_code == 200
            assert sync_out.json()["new_count"] == 1

            listed = client.get("/api/v1/gmail/emails", headers=headers)
            msg_id = listed.json()["items"][0]["id"]
            detail = client.get(f"/api/v1/gmail/emails/{msg_id}", headers=headers)
            assert detail.status_code == 200
            assert detail.json()["body_text"] == "Full body content from Gmail!"
    finally:
        get_settings.cache_clear()
