"""Tests for automation rules engine, analytics dashboard API, and settings."""


def _bootstrap_user(client, email: str = "rulesuser@example.com") -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Rules Tester", "password": "Password123!"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    conn = client.post("/api/v1/gmail/connect-demo", headers=headers)
    assert conn.status_code == 200
    return headers


def test_automation_rules_crud_and_execution(client) -> None:
    headers = _bootstrap_user(client)

    # Seed starter rules
    seeded = client.post("/api/v1/rules/seed-defaults", headers=headers)
    assert seeded.status_code == 200
    assert len(seeded.json()) == 4

    # Create a custom rule that generates a draft for Stripe receipts
    custom = client.post(
        "/api/v1/rules",
        headers=headers,
        json={
            "name": "Label Billing Receipts",
            "description": "Tag Stripe billing messages",
            "condition_type": "sender_contains",
            "condition_value": "stripe.com",
            "action_type": "apply_label",
            "action_value": "FINANCE",
            "priority": 3,
        },
    )
    assert custom.status_code == 201
    custom_id = custom.json()["id"]

    # Run rules against synced inbox
    run_resp = client.post("/api/v1/rules/run", headers=headers)
    assert run_resp.status_code == 200
    run_data = run_resp.json()
    assert run_data["evaluated_emails"] == 10
    assert run_data["rules_triggered"] >= 3

    # Verify draft rule only created editable drafts (status=draft, never sent)
    drafts = client.get("/api/v1/ai/drafts", headers=headers).json()
    assert len(drafts) >= 1
    assert all(d["status"] == "draft" for d in drafts)

    # Toggle and delete custom rule
    toggled = client.patch(
        f"/api/v1/rules/{custom_id}",
        headers=headers,
        json={"is_active": False},
    )
    assert toggled.status_code == 200
    assert toggled.json()["is_active"] is False

    deleted = client.delete(f"/api/v1/rules/{custom_id}", headers=headers)
    assert deleted.status_code == 200


def test_analytics_overview_and_settings(client) -> None:
    headers = _bootstrap_user(client, email="analyticsuser@example.com")
    client.post("/api/v1/rules/seed-defaults", headers=headers)
    client.post("/api/v1/rules/run", headers=headers)

    analytics = client.get("/api/v1/analytics/overview", headers=headers)
    assert analytics.status_code == 200
    data = analytics.json()
    assert data["total_emails"] == 10
    assert data["categorized_emails"] == 10
    assert data["important_emails"] >= 2
    assert data["unread_emails"] >= 1
    assert data["ai_drafts_count"] >= 1
    assert data["active_rules_count"] == 4
    assert len(data["category_breakdown"]) == 7
    assert len(data["weekly_activity"]) == 7
    assert len(data["recent_activity"]) >= 1

    # Settings GET & PATCH
    settings_get = client.get("/api/v1/settings", headers=headers)
    assert settings_get.status_code == 200
    assert settings_get.json()["demo_mode_enabled"] is True

    settings_patch = client.patch(
        "/api/v1/settings",
        headers=headers,
        json={
            "full_name": "Updated Analytics User",
            "ai_provider_preference": "claude",
            "notification_preferences": {
                "email_alerts": True,
                "urgent_digest": True,
                "rule_notifications": False,
                "draft_ready": True,
            },
        },
    )
    assert settings_patch.status_code == 200
    updated_user = settings_patch.json()["user"]
    assert updated_user["full_name"] == "Updated Analytics User"
    assert updated_user["ai_provider_preference"] == "claude"
    assert updated_user["notification_preferences"]["rule_notifications"] is False

    logs = client.get("/api/v1/settings/activity-logs?limit=10", headers=headers)
    assert logs.status_code == 200
    assert len(logs.json()) >= 2
