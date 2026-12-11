"""End-to-end workflow and multi-tenant authorization isolation tests."""


def test_cross_user_isolation_and_full_lifecycle(client) -> None:
    # Register User A and User B
    user_a = client.post(
        "/api/v1/auth/register",
        json={"email": "usera@example.com", "full_name": "User A", "password": "Password123!"},
    ).json()
    user_b = client.post(
        "/api/v1/auth/register",
        json={"email": "userb@example.com", "full_name": "User B", "password": "Password123!"},
    ).json()
    headers_a = {"Authorization": f"Bearer {user_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {user_b['access_token']}"}

    # User A connects Demo Gmail, creates rule, runs rules, generates draft
    assert client.post("/api/v1/gmail/connect-demo", headers=headers_a).status_code == 200
    rule_resp = client.post(
        "/api/v1/rules",
        headers=headers_a,
        json={
            "name": "Tag Stripe Finance",
            "condition_type": "sender_contains",
            "condition_value": "stripe.com",
            "action_type": "apply_label",
            "action_value": "FINANCE",
            "priority": 1,
        },
    )
    assert rule_resp.status_code == 201
    rule_id = rule_resp.json()["id"]

    assert client.post("/api/v1/rules/run", headers=headers_a).status_code == 200

    emails_a = client.get("/api/v1/gmail/emails?search=Stripe", headers=headers_a).json()["items"]
    assert len(emails_a) == 1
    stripe_email = emails_a[0]
    assert "FINANCE" in stripe_email["labels"]

    draft = client.post(
        f"/api/v1/ai/reply/{stripe_email['id']}",
        headers=headers_a,
        json={"tone": "formal"},
    ).json()

    # User B must NOT be able to view User A's email, edit/send User A's draft, or modify User A's rule
    assert client.get(f"/api/v1/gmail/emails/{stripe_email['id']}", headers=headers_b).status_code == 404
    assert client.post(f"/api/v1/ai/summarize/{stripe_email['id']}", headers=headers_b).status_code == 404
    assert (
        client.patch(
            f"/api/v1/ai/drafts/{draft['id']}",
            headers=headers_b,
            json={"body": "Tampered"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/ai/drafts/{draft['id']}/send",
            headers=headers_b,
            json={"confirmed": True},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/rules/{rule_id}", headers=headers_b).status_code == 404

    # User A confirms send -> succeeds, then analytics reflects sent draft
    sent = client.post(
        f"/api/v1/ai/drafts/{draft['id']}/send",
        headers=headers_a,
        json={"confirmed": True},
    )
    assert sent.status_code == 200
    assert sent.json()["status"] == "sent"

    # Disconnecting Gmail prevents further sends on new drafts
    assert client.delete("/api/v1/gmail/disconnect", headers=headers_a).status_code == 200
    draft2 = client.post(
        f"/api/v1/ai/reply/{stripe_email['id']}",
        headers=headers_a,
        json={"tone": "friendly"},
    ).json()
    send_while_disconnected = client.post(
        f"/api/v1/ai/drafts/{draft2['id']}/send",
        headers=headers_a,
        json={"confirmed": True},
    )
    assert send_while_disconnected.status_code == 400
