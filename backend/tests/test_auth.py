"""API tests for user registration, login, JWT protection, Google OAuth, and demo sign-in."""

from unittest.mock import MagicMock, patch

from app.core.config import get_settings
from app.core.security import create_oauth_state_token


def test_health_endpoint(client) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["app"] == "SmartMail AI"


def test_register_login_and_me_flow(client) -> None:
    # Register
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "gaurav@example.com",
            "full_name": "Gaurav Dev",
            "password": "StrongPassword123",
        },
    )
    assert reg_resp.status_code == 201
    reg_data = reg_resp.json()
    assert reg_data["token_type"] == "bearer"
    assert reg_data["user"]["email"] == "gaurav@example.com"
    assert "hashed_password" not in reg_data["user"]

    # Duplicate email returns 409
    dup_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "gaurav@example.com",
            "full_name": "Gaurav Duplicate",
            "password": "StrongPassword123",
        },
    )
    assert dup_resp.status_code == 409

    # Login with wrong password returns 401
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "gaurav@example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401

    # Login with valid password succeeds
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "gaurav@example.com", "password": "StrongPassword123"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    # Protected /me without token -> 401
    assert client.get("/api/v1/auth/me").status_code == 401
    assert (
        client.get("/api/v1/auth/me", headers={"Authorization": "Bearer bad-token"}).status_code
        == 401
    )

    # Protected /me with valid JWT -> 200
    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "gaurav@example.com"


def test_demo_login_creates_and_returns_jwt(client) -> None:
    resp = client.post("/api/v1/auth/demo-login")
    assert resp.status_code == 200
    data = resp.json()
    assert data["user"]["email"] == "demo@smartmail.ai"
    assert data["access_token"]


def test_google_oauth_url_and_callback(client, monkeypatch) -> None:
    # Default environment has no Google OAuth keys -> demo mode indicator
    url_resp = client.get("/api/v1/auth/google/url")
    assert url_resp.status_code == 200
    assert url_resp.json()["mode"] == "demo"

    # Configure Google OAuth credentials via monkeypatch and clear cache
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "test-client-secret")
    get_settings.cache_clear()

    try:
        oauth_url_resp = client.get("/api/v1/auth/google/url")
        assert oauth_url_resp.status_code == 200
        oauth_body = oauth_url_resp.json()
        assert oauth_body["mode"] == "oauth"
        assert "accounts.google.com/o/oauth2/v2/auth" in oauth_body["auth_url"]

        # Mock httpx token + userinfo exchange in callback
        state = create_oauth_state_token(purpose="google_login")
        mock_token_resp = MagicMock()
        mock_token_resp.json.return_value = {"access_token": "google-access-token"}
        mock_token_resp.raise_for_status.return_value = None

        mock_user_resp = MagicMock()
        mock_user_resp.json.return_value = {
            "sub": "google-sub-999",
            "email": "oauth.user@gmail.com",
            "name": "OAuth User",
        }
        mock_user_resp.raise_for_status.return_value = None

        mock_client = MagicMock()
        mock_client.__enter__.return_value = mock_client
        mock_client.post.return_value = mock_token_resp
        mock_client.get.return_value = mock_user_resp

        with patch("app.api.routes.auth.httpx.Client", return_value=mock_client):
            cb_resp = client.get(
                f"/api/v1/auth/google/callback?code=auth-code-123&state={state}&format=json"
            )
        assert cb_resp.status_code == 200
        cb_data = cb_resp.json()
        assert cb_data["user"]["email"] == "oauth.user@gmail.com"
        assert cb_data["user"]["auth_provider"] == "google"
        assert cb_data["access_token"]

        # Invalid state fails with 400
        bad_cb = client.get(
            "/api/v1/auth/google/callback?code=auth-code-123&state=invalid-state&format=json"
        )
        assert bad_cb.status_code == 400
    finally:
        get_settings.cache_clear()
