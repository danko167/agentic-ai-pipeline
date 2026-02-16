from pathlib import Path
from uuid import uuid4

from app.db.models import EmailMessage, LLMExtraction, M365Mailbox, PipelineRun, Setting
from app.exports.email_export import export_email_run


def test_export_email_run_writes_csv_and_is_idempotent(db_session, tmp_path):
    db_session.add(Setting(key="storage_location", value=str(tmp_path)))

    mailbox = M365Mailbox(mailbox="user@example.com", mode="ACTIVE", export_format="csv")
    db_session.add(mailbox)
    db_session.commit()

    email = EmailMessage(
        mailbox=mailbox.mailbox,
        provider_message_id="msg-1",
        from_email="from@example.com",
        subject="Order status",
        body_raw="Hello",
        body_normalized="Hello",
    )
    db_session.add(email)
    db_session.commit()

    run_id = str(uuid4())
    db_session.add(PipelineRun(id=run_id, email_id=email.id, mode="ACTIVE", status="CREATED"))
    db_session.commit()

    extraction = LLMExtraction(
        run_id=run_id,
        model="test",
        prompt_version="v1",
        prompt_hash="hash",
        raw_output="",
        parsed_json={"extracted_fields": {"order_id": "A1"}},
        intent="order_status",
        confidence_model=90,
        confidence_final=90,
        prompt_tokens=1,
        completion_tokens=1,
        total_tokens=2,
    )

    ok = export_email_run(
        db_session,
        email=email,
        extraction=extraction,
        mailbox_id=mailbox.id,
        mode="ACTIVE",
        run_id=run_id,
    )
    assert ok is True

    export_dir = Path(tmp_path) / "user_example.com"
    files = list(export_dir.glob("*.csv"))
    assert len(files) == 1

    ok_again = export_email_run(
        db_session,
        email=email,
        extraction=extraction,
        mailbox_id=mailbox.id,
        mode="ACTIVE",
        run_id=run_id,
    )
    assert ok_again is False
