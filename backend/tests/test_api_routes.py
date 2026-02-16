from datetime import datetime, timezone

from app.db.models import EmailMessage, Intent, LLMExtraction, M365Mailbox, PipelineRun, Setting


def test_settings_roundtrip(client):
    resp = client.get("/api/settings")
    assert resp.status_code == 200
    assert resp.json() == {
        "storage_location": None,
        "m365_sync_lookback_hours": None,
    }

    resp = client.put(
        "/api/settings",
        json={"storage_location": "C:/tmp/exports", "m365_sync_lookback_hours": 12},
    )
    assert resp.status_code == 200
    assert resp.json() == {
        "storage_location": "C:/tmp/exports",
        "m365_sync_lookback_hours": 12,
    }


def test_intents_create_and_list(client, db_session):
    mailbox = M365Mailbox(mailbox="user@example.com")
    db_session.add(mailbox)
    db_session.commit()

    resp = client.post(
        "/api/intents",
        json={
            "mailbox_id": mailbox.id,
            "name": "order status",
            "description": "",
            "examples": [],
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["mailbox_id"] == mailbox.id
    assert data["name"] == "order status"

    resp = client.get("/api/intents")
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 1
    assert items[0]["name"] == "order status"


def test_emails_list_empty(client):
    resp = client.get("/api/emails")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["items"] == []
    assert payload["total"] == 0


def test_emails_rerun_triggers_pipeline(client, db_session, monkeypatch):
    mailbox = M365Mailbox(mailbox="user@example.com")
    db_session.add(mailbox)
    db_session.commit()

    email = EmailMessage(
        mailbox=mailbox.mailbox,
        provider_message_id="msg-1",
        from_email="from@example.com",
        subject="Test",
        body_raw="Hello",
        body_normalized="Hello",
    )
    db_session.add(email)
    db_session.commit()

    monkeypatch.setattr("app.api.routes.emails.run_intent_pipeline", lambda **kwargs: None)

    resp = client.post(f"/api/emails/{email.id}/rerun")
    assert resp.status_code == 200
    assert resp.json()["id"] == email.id


def test_integrations_subscriptions_flow(client, db_session, monkeypatch):
    from app.api.routes import integrations_m365

    expected = {
        "subscription_id": "sub-1",
        "mailbox": "user@example.com",
        "resource": "/users/user@example.com/messages",
        "change_type": "created",
        "notification_url": "https://example.com/webhooks/m365",
        "expiration_utc": datetime.now(timezone.utc),
        "client_state": "state",
    }

    monkeypatch.setattr(integrations_m365, "create_mail_subscription", lambda mailbox: expected)
    monkeypatch.setattr(integrations_m365, "list_subscriptions", lambda: [expected])
    monkeypatch.setattr(integrations_m365, "delete_subscription", lambda sub_id: None)

    resp = client.post("/api/integrations/m365/subscriptions", json={"mailbox": "user@example.com"})
    assert resp.status_code == 200
    assert resp.json()["subscription_id"] == "sub-1"

    resp = client.get("/api/integrations/m365/subscriptions")
    assert resp.status_code == 200
    assert len(resp.json()) == 1

    resp = client.delete("/api/integrations/m365/subscriptions/sub-1")
    assert resp.status_code == 200
    assert resp.json()["deleted"] == "sub-1"


def test_integrations_sync_endpoint(client, monkeypatch):
    from app.api.routes import integrations_m365

    monkeypatch.setattr(
        integrations_m365,
        "sync_missed_emails",
        lambda lookback_hours=None, mailbox_filter=None: {"enqueued_total": 2, "per_mailbox": {}},
    )

    resp = client.post("/api/integrations/m365/sync", json={"lookback_hours": 2})
    assert resp.status_code == 200
    assert resp.json()["enqueued_total"] == 2


def test_integrations_sync_rejects_invalid_lookback(client):
    resp = client.post("/api/integrations/m365/sync", json={"lookback_hours": 0})
    assert resp.status_code == 400
    assert "lookback_hours" in resp.json()["detail"]

    resp = client.post("/api/integrations/m365/sync", json={"lookback_hours": 49})
    assert resp.status_code == 400
    assert "lookback_hours" in resp.json()["detail"]


def test_mailbox_mode_requires_storage_location(client, db_session):
    mailbox = M365Mailbox(mailbox="user@example.com")
    db_session.add(mailbox)
    db_session.commit()

    resp = client.patch(
        f"/api/integrations/m365/mailboxes/{mailbox.id}/mode",
        json={"mode": "ACTIVE"},
    )
    assert resp.status_code == 400
    assert "storage location" in resp.json()["detail"].lower()

    db_session.add(Setting(key="storage_location", value="C:/tmp/exports"))
    db_session.commit()

    resp = client.patch(
        f"/api/integrations/m365/mailboxes/{mailbox.id}/mode",
        json={"mode": "ACTIVE"},
    )
    assert resp.status_code == 200
    assert resp.json()["mode"] == "ACTIVE"


def test_mailbox_flag_updates(client, db_session):
    mailbox = M365Mailbox(mailbox="user@example.com")
    db_session.add(mailbox)
    db_session.commit()

    resp = client.patch(
        f"/api/integrations/m365/mailboxes/{mailbox.id}/move-intent-folders",
        json={"move_emails_to_intent_folders": False},
    )
    assert resp.status_code == 200
    assert resp.json()["move_emails_to_intent_folders"] is False

    resp = client.patch(
        f"/api/integrations/m365/mailboxes/{mailbox.id}/auto-reply",
        json={"auto_reply_enabled": False},
    )
    assert resp.status_code == 200
    assert resp.json()["auto_reply_enabled"] is False


def test_stats_endpoint(client, db_session, monkeypatch):
    from app.api.routes import stats as stats_routes

    mailbox = M365Mailbox(mailbox="user@example.com")
    db_session.add(mailbox)
    db_session.commit()

    email = EmailMessage(
        mailbox=mailbox.mailbox,
        provider_message_id="msg-1",
        from_email="from@example.com",
        subject="Test",
        body_raw="Hello",
        body_normalized="Hello",
    )
    db_session.add(email)
    db_session.commit()

    run = PipelineRun(email_id=email.id, mode="OBSERVE", status="CREATED")
    db_session.add(run)
    db_session.commit()

    extraction = LLMExtraction(
        run_id=run.id,
        model="test",
        prompt_version="v1",
        prompt_hash="hash",
        raw_output="",
        parsed_json={"extracted_fields": {}},
        intent="order_status",
        confidence_model=90,
        confidence_final=90,
        prompt_tokens=1,
        completion_tokens=1,
        total_tokens=2,
    )
    db_session.add(extraction)
    db_session.commit()

    monkeypatch.setattr(stats_routes, "list_subscriptions", lambda: ["sub"])

    resp = client.get("/api/stats")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["overview"]["mailboxes"] == 1
    assert payload["overview"]["emails"] == 1
    assert payload["overview"]["subscriptions"] == 1
