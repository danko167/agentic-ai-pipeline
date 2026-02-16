from datetime import datetime, timedelta, timezone

from app.db.models import EmailMessage, M365Mailbox
from workers.m365_processing import process_m365_notification
from workers.m365_subscriptions import check_and_renew_subscriptions


def test_check_and_renew_subscriptions(monkeypatch):
    now = datetime.now(timezone.utc)
    expiring = now + timedelta(hours=1)
    later = now + timedelta(hours=24)

    subscriptions = [
        {"subscription_id": "sub-1", "expiration_utc": expiring},
        {"subscription_id": "sub-2", "expiration_utc": later},
    ]

    renewed = []

    monkeypatch.setattr("workers.m365_subscriptions.list_subscriptions", lambda: subscriptions)
    monkeypatch.setattr("workers.m365_subscriptions.renew_subscription", lambda sub_id: renewed.append(sub_id))

    check_and_renew_subscriptions()
    assert renewed == ["sub-1"]


def test_process_m365_notification_creates_email(db_session, monkeypatch):
    import app.db.session as session_module

    monkeypatch.setattr("workers.m365_processing.SessionLocal", session_module.SessionLocal)

    mailbox = M365Mailbox(mailbox="user@example.com")
    db_session.add(mailbox)
    db_session.commit()

    def fake_get_message(user_upn, message_id):
        return {
            "id": message_id,
            "internetMessageId": "<msg-1>",
            "subject": "Test",
            "from": {"emailAddress": {"address": "from@example.com"}},
            "receivedDateTime": "2026-02-12T10:43:18Z",
            "body": {"content": "Hello"},
        }

    monkeypatch.setattr("workers.m365_processing.get_message", fake_get_message)
    monkeypatch.setattr("workers.m365_processing.run_intent_pipeline", lambda **kwargs: None)

    job = {
        "type": "process_m365_notification",
        "resource": "users/user@example.com/messages/abc",
        "mailbox": "user@example.com",
        "notification": {},
    }

    process_m365_notification(job)

    stored = (
        db_session.query(EmailMessage)
        .filter(EmailMessage.provider_message_id == "abc")
        .one_or_none()
    )
    assert stored is not None
    assert stored.mailbox == "user@example.com"
