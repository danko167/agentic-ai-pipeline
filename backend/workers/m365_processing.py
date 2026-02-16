import logging
from datetime import datetime
from typing import Optional

from bs4 import BeautifulSoup

from app.db.session import SessionLocal
from app.db.models import EmailMessage, M365Mailbox, PipelineRun
from app.integrations.m365.messages import get_message
from app.integrations.m365.utils import resolve_mailbox_identifier
from app.intent.cleanup import clean_email_text
from app.intent.pipeline import run_intent_pipeline

log = logging.getLogger("worker.m365")


def _normalize_html_body(html: str) -> str:
    """
    Convert HTML email body to clean plain text.
    - Strips HTML tags
    - Normalizes whitespace
    - Preserves line breaks
    """
    if not html or not html.strip():
        return ""

    try:
        soup = BeautifulSoup(html, "html.parser")

        # Remove script and style elements
        for script in soup(["script", "style"]):
            script.decompose()

        # Get text
        text = soup.get_text()

        cleaned = clean_email_text(text.strip())
        if cleaned:
            return cleaned

        # Fallback: avoid losing the message if cleanup strips everything.
        return text.strip()
    except Exception:
        log.warning("Failed to parse HTML body, returning as-is")
        return clean_email_text(html)


def _parse_graph_dt(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    # e.g. "2026-02-12T10:43:18Z"
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except Exception:
        return None


def upsert_email(
    db,
    mailbox: str,
    provider_message_id: str,
    internet_message_id: Optional[str],
    from_email: str,
    subject: str,
    body_raw: str,
    received_at: Optional[datetime],
):
    email = (
        db.query(EmailMessage)
        .filter(EmailMessage.provider == "m365")
        .filter(EmailMessage.mailbox == mailbox)
        .filter(EmailMessage.provider_message_id == provider_message_id)
        .one_or_none()
    )

    body_normalized = _normalize_html_body(body_raw)

    if email is None:
        email = EmailMessage(
            provider="m365",
            mailbox=mailbox,
            provider_message_id=provider_message_id,
            internet_message_id=internet_message_id,
            from_email=from_email or "",
            subject=subject or "",
            body_raw=body_raw or "",
            body_normalized=body_normalized,
            received_at=received_at,
            status="INGESTED",
        )
        db.add(email)
        db.commit()
        db.refresh(email)
        return email, True

    # Optional: update fields if reprocessed
    email.internet_message_id = internet_message_id
    email.from_email = from_email or email.from_email
    email.subject = subject or email.subject
    email.body_raw = body_raw or email.body_raw
    email.body_normalized = body_normalized
    email.received_at = received_at or email.received_at
    db.commit()
    return email, False


def process_m365_notification(job: dict) -> None:
    mailbox = job.get("mailbox", "")
    resource = job.get("resource", "")

    # resource format usually:
    # users/{user-id-or-upn}/mailFolders('Inbox')/messages/{message-id}
    message_id = resource.split("/")[-1] if resource else ""
    if not mailbox or not message_id:
        raise RuntimeError(f"Missing mailbox/message_id. mailbox={mailbox} resource={resource}")

    db = SessionLocal()
    try:
        mailbox_row = db.get(M365Mailbox, mailbox)
        if mailbox_row:
            mailbox = mailbox_row.mailbox

        resolved_mailbox = resolve_mailbox_identifier(mailbox)
        if resolved_mailbox != mailbox:
            log.info("Resolved mailbox id %s -> %s", mailbox, resolved_mailbox)
            mailbox = resolved_mailbox

        msg = get_message(user_upn=mailbox, message_id=message_id)

        from_email = (
            (msg.get("from") or {})
            .get("emailAddress", {})
            .get("address", "")
            or ""
        )
        subject = msg.get("subject") or ""
        internet_message_id = msg.get("internetMessageId")
        received_at = _parse_graph_dt(msg.get("receivedDateTime"))

        body_obj = msg.get("body") or {}
        body_raw = body_obj.get("content") or ""

        email, created = upsert_email(
            db=db,
            mailbox=mailbox,
            provider_message_id=msg.get("id") or message_id,
            internet_message_id=internet_message_id,
            from_email=from_email,
            subject=subject,
            body_raw=body_raw,
            received_at=received_at,
        )

        if not created:
            existing_run = (
                db.query(PipelineRun)
                .filter(PipelineRun.email_id == email.id)
                .first()
            )
            if existing_run:
                log.info("Skipping duplicate processing for email_id=%s", email.id)
                return

        if mailbox_row is None:
            mailbox_row = (
                db.query(M365Mailbox)
                .filter(M365Mailbox.mailbox == mailbox)
                .one_or_none()
            )
        if mailbox_row is None:
            mailboxes = db.query(M365Mailbox).all()
            if len(mailboxes) == 1:
                mailbox_row = mailboxes[0]
            else:
                log.warning("No mailbox config match for '%s'", mailbox)
        mode = mailbox_row.mode if mailbox_row else "OBSERVE"
        mailbox_id = mailbox_row.id if mailbox_row else None

        run_intent_pipeline(
            db=db,
            email=email,
            mode=mode,
            mailbox_id=mailbox_id,
        )
        log.info(
            "Stored email id=%s created=%s provider_message_id=%s",
            email.id,
            created,
            email.provider_message_id,
        )
    finally:
        db.close()
