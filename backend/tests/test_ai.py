"""Tests for AI classification, summarization, draft editing, and confirmed sending."""

from unittest.mock import patch


def _setup_user_with_demo_inbox(client, email: str = "aiuser@example.com") -> tuple[dict, list[dict]]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "AI Tester", "password": "Password123!"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    conn = client.post("/api/v1/gmail/connect-demo", headers=headers)
    assert conn.status_code == 200

    emails = client.get("/api/v1/gmail/emails", headers=headers).json()["items"]
    assert len(emails) == 10
    return headers, emails


def test_ai_classification_across_categories(client) -> None:
    headers, emails = _setup_user_with_demo_inbox(client)

    categories_found = {item["category"]["name"] for item in emails if item["category"]}
    # Demo inbox includes Urgent, Work, Important, Personal, Promotions, Spam, General
    assert {"Urgent", "Work", "Important", "Personal", "Promotions", "Spam", "General"}.issubset(
        categories_found
    )

    # Single email re-classification using mocked Gemini/Claude JSON output
    target_id = emails[0]["id"]
    with patch(
        "app.services.ai_service.resolve_ai_provider", return_value="gemini"
    ), patch(
        "app.services.ai_service._call_llm",
        return_value='```json\n{"category": "Important", "confidence": 0.99, "reason": "Executive escalation"}\n```',
    ):
        resp = client.post(f"/api/v1/ai/classify/{target_id}", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["category"]["name"] == "Important"
    assert body["confidence"] == 0.99
    assert body["provider_used"] == "gemini"


def test_ai_summarization_extracts_action_items_and_deadlines(client) -> None:
    headers, emails = _setup_user_with_demo_inbox(client, email="sumuser@example.com")
    urgent_email = next(e for e in emails if "Latency Spike" in e["subject"])

    resp = client.post(f"/api/v1/ai/summarize/{urgent_email['id']}", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["summary"]
    assert len(data["action_items"]) >= 1
    assert len(data["deadlines"]) >= 1
    assert len(data["important_dates"]) >= 1


def test_ai_reply_tones_edit_preview_and_confirmed_send(client) -> None:
    headers, emails = _setup_user_with_demo_inbox(client, email="replyuser@example.com")
    target = emails[1]

    for tone in ("professional", "friendly", "formal"):
        gen = client.post(
            f"/api/v1/ai/reply/{target['id']}",
            headers=headers,
            json={"tone": tone, "instructions": "Confirm availability for Thursday."},
        )
        assert gen.status_code == 201
        assert gen.json()["tone"] == tone
        assert gen.json()["status"] == "draft"

    drafts = client.get(f"/api/v1/ai/drafts?email_id={target['id']}", headers=headers).json()
    assert len(drafts) == 3
    draft_id = drafts[0]["id"]

    # Edit draft
    edit_resp = client.patch(
        f"/api/v1/ai/drafts/{draft_id}",
        headers=headers,
        json={"body": "Updated edited reply body with exact timeline."},
    )
    assert edit_resp.status_code == 200
    assert edit_resp.json()["status"] == "edited"

    # Attempting to send without confirmed=True MUST be rejected
    unconfirmed = client.post(
        f"/api/v1/ai/drafts/{draft_id}/send",
        headers=headers,
        json={"confirmed": False},
    )
    assert unconfirmed.status_code == 400

    # Confirming send dispatches email and updates status to sent
    confirmed = client.post(
        f"/api/v1/ai/drafts/{draft_id}/send",
        headers=headers,
        json={"confirmed": True},
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "sent"
    assert confirmed.json()["sent_at"] is not None

    # Discard a remaining unsent draft
    other_draft_id = drafts[1]["id"]
    discard = client.delete(f"/api/v1/ai/drafts/{other_draft_id}", headers=headers)
    assert discard.status_code == 200
    assert discard.json()["discarded"] is True
