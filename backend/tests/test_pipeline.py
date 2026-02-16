from app.db.models import EmailMessage, Intent, LLMExtraction, M365Mailbox, M365MailboxIntentFieldConfig
from app.intent.pipeline import run_intent_pipeline


def test_run_intent_pipeline_uses_intent_override(db_session, monkeypatch):
    mailbox = M365Mailbox(mailbox="user@example.com")
    db_session.add(mailbox)
    db_session.commit()

    intent = Intent(mailbox_id=mailbox.id, name="Order Status", description="", examples=[])
    db_session.add(intent)
    db_session.commit()

    db_session.add(
        M365MailboxIntentFieldConfig(
            mailbox_id=mailbox.id,
            intent_id=intent.id,
            field_config=[{"name": "order_id", "required": True}],
        )
    )
    db_session.commit()

    email = EmailMessage(
        mailbox=mailbox.mailbox,
        provider_message_id="msg-1",
        from_email="from@example.com",
        subject="Order status",
        body_raw="Where is my order A1?",
        body_normalized="Where is my order A1?",
    )
    db_session.add(email)
    db_session.commit()

    def fake_classify_intent(**kwargs):
        parsed = {
            "intent_scores": [{"intent": "order status", "score": 0.9}],
            "extracted_fields": {},
        }
        return parsed, "raw", {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}

    def fake_extract_fields(**kwargs):
        parsed = {"extracted_fields": {"order_id": "A1"}}
        return parsed, "raw2", {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}

    monkeypatch.setattr("app.intent.client.classify_intent", fake_classify_intent)
    monkeypatch.setattr("app.intent.client.extract_fields", fake_extract_fields)

    run = run_intent_pipeline(
        db=db_session,
        email=email,
        mode="OBSERVE",
        mailbox_id=mailbox.id,
    )

    extraction = (
        db_session.query(LLMExtraction)
        .filter(LLMExtraction.run_id == run.id)
        .one()
    )
    assert extraction.parsed_json["extracted_fields"]["order_id"] == "A1"


def test_run_intent_pipeline_stores_suggested_fields(db_session, monkeypatch):
    mailbox = M365Mailbox(mailbox="user@example.com")
    db_session.add(mailbox)
    db_session.commit()

    intent = Intent(mailbox_id=mailbox.id, name="Order Status", description="", examples=[])
    db_session.add(intent)
    db_session.commit()

    email = EmailMessage(
        mailbox=mailbox.mailbox,
        provider_message_id="msg-2",
        from_email="from@example.com",
        subject="Order status",
        body_raw="Where is my order A2?",
        body_normalized="Where is my order A2?",
    )
    db_session.add(email)
    db_session.commit()

    def fake_classify_intent(**kwargs):
        parsed = {
            "intent_scores": [{"intent": "order status", "score": 0.9}],
            "extracted_fields": {},
            "suggested_fields": [
                {"name": "order_id", "type": "string", "required": True},
            ],
        }
        return parsed, "raw", {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}

    monkeypatch.setattr("app.intent.client.classify_intent", fake_classify_intent)

    run_intent_pipeline(
        db=db_session,
        email=email,
        mode="OBSERVE",
        mailbox_id=mailbox.id,
    )

    row = (
        db_session.query(M365MailboxIntentFieldConfig)
        .filter(M365MailboxIntentFieldConfig.intent_id == intent.id)
        .one_or_none()
    )
    assert row is not None
    assert row.field_config
    assert row.field_config[0]["name"] == "order_id"
