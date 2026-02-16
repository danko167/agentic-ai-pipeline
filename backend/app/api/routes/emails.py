import logging

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy import select, func, and_
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db.models import (
    EmailMessage,
    LLMExtraction,
    PipelineRun,
    ReviewFeedback,
    M365Mailbox,
    M365MailboxIntentFieldConfig,
    Intent,
)
from app.schemas.email import (
    EmailListItem,
    EmailListResponse,
    EmailDetail,
    ExtractionSummary,
    FeedbackSummary,
    ExtractionConfigSummary,
)
from app.intent.parsing import _normalize_intent_name
from app.intent.pipeline import run_intent_pipeline
from app.schemas.feedback import FeedbackCreate
from app.integrations.m365.messages import get_or_create_mail_folder, move_message_to_folder
from app.integrations.m365.utils import resolve_mailbox_identifier

log = logging.getLogger("api.emails")

router = APIRouter(prefix="/api/emails", tags=["emails"])


def _extract_fields(parsed_json: dict) -> dict:
    if not isinstance(parsed_json, dict):
        return {}

    fields = parsed_json.get("extracted_fields")
    if fields is None:
        fields = parsed_json.get("fields")
    return fields if isinstance(fields, dict) else {}


def _get_mailbox_row(db: Session, email: EmailMessage) -> M365Mailbox | None:
    """
    Resolve the mailbox record for an email (email.mailbox is the mailbox address string).
    """
    mailbox = (
        db.execute(select(M365Mailbox).where(M365Mailbox.mailbox == email.mailbox))
        .scalars()
        .first()
    )
    if mailbox:
        return mailbox

    # Dev convenience: if only one mailbox exists, assume it
    mailboxes = db.execute(select(M365Mailbox)).scalars().all()
    if len(mailboxes) == 1:
        return mailboxes[0]

    return None


def _resolve_extraction_config(
    db: Session, email: EmailMessage, intent_name: str
) -> ExtractionConfigSummary:
    """
    Option A: intents are mailbox-scoped.
    We only match intent within the email's mailbox.
    """
    mailbox = _get_mailbox_row(db, email)
    mailbox_id = mailbox.id if mailbox else None

    if not mailbox or not intent_name:
        return ExtractionConfigSummary(source="none", field_count=0, field_names=[])

    normalized = _normalize_intent_name(intent_name)

    # Find intent in THIS mailbox by normalized name
    intent_row = (
        db.execute(
            select(Intent)
            .where(Intent.mailbox_id == mailbox.id)
        )
        .scalars()
        .all()
    )
    intent_row = next(
        (i for i in intent_row if _normalize_intent_name(i.name) == normalized),
        None,
    )

    if not intent_row:
        return ExtractionConfigSummary(source="none", field_count=0, field_names=[])

    row = (
        db.execute(
            select(M365MailboxIntentFieldConfig)
            .where(M365MailboxIntentFieldConfig.mailbox_id == mailbox.id)
            .where(M365MailboxIntentFieldConfig.intent_id == intent_row.id)
        )
        .scalars()
        .first()
    )

    if row and row.field_config:
        field_names = [
            str(field.get("name") or "").strip()
            for field in row.field_config
            if isinstance(field, dict) and str(field.get("name") or "").strip()
        ]
        return ExtractionConfigSummary(
            source="intent",
            field_count=len(field_names),
            field_names=sorted(field_names),
            intent_id=intent_row.id,
            mailbox_id=mailbox.id,
        )

    return ExtractionConfigSummary(source="none", field_count=0, field_names=[])


def _get_latest_extraction(db: Session, email: EmailMessage) -> ExtractionSummary | None:
    row = (
        db.execute(
            select(LLMExtraction, PipelineRun)
            .join(PipelineRun, LLMExtraction.run_id == PipelineRun.id)
            .where(PipelineRun.email_id == email.id)
            .order_by(PipelineRun.created_at.desc())
            .limit(1)
        )
        .first()
    )

    if not row:
        return None

    extraction, _run = row
    confidence = extraction.confidence_final or extraction.confidence_model or 0
    fields = _extract_fields(extraction.parsed_json)
    config = _resolve_extraction_config(db, email, extraction.intent)

    return ExtractionSummary(
        intent=extraction.intent,
        confidence=confidence,
        fields=fields,
        prompt_tokens=extraction.prompt_tokens or 0,
        completion_tokens=extraction.completion_tokens or 0,
        total_tokens=extraction.total_tokens or 0,
        config=config,
    )


def _get_latest_feedback(db: Session, email_id: str) -> FeedbackSummary | None:
    row = (
        db.execute(
            select(ReviewFeedback)
            .where(ReviewFeedback.email_id == email_id)
            .order_by(ReviewFeedback.created_at.desc())
            .limit(1)
        )
        .scalars()
        .first()
    )

    if not row:
        return None

    return FeedbackSummary(
        is_correct=row.is_correct,
        predicted_intent=row.predicted_intent,
        correct_intent=row.correct_intent,
        created_at=row.created_at,
    )


def _get_emails_for_intent(db: Session, mailbox: M365Mailbox, intent_name: str) -> list[EmailMessage]:
    intent_norm = _normalize_intent_name(intent_name)

    latest_run_subq = (
        select(
            PipelineRun.email_id.label("email_id"),
            func.max(PipelineRun.created_at).label("max_created"),
        )
        .group_by(PipelineRun.email_id)
        .subquery()
    )

    latest_run_ids = (
        select(PipelineRun.id.label("run_id"))
        .join(
            latest_run_subq,
            and_(
                PipelineRun.email_id == latest_run_subq.c.email_id,
                PipelineRun.created_at == latest_run_subq.c.max_created,
            ),
        )
        .subquery()
    )

    stmt = (
        select(EmailMessage)
        .join(PipelineRun, PipelineRun.email_id == EmailMessage.id)
        .join(LLMExtraction, LLMExtraction.run_id == PipelineRun.id)
        .where(PipelineRun.id.in_(select(latest_run_ids.c.run_id)))
        .where(EmailMessage.mailbox == mailbox.mailbox)
        .where((LLMExtraction.intent == intent_name) | (LLMExtraction.intent == intent_norm))
    )

    return db.execute(stmt).scalars().all()


def _ensure_folder_and_move_emails(db: Session, mailbox: M365Mailbox, intent_name: str) -> None:
    if not mailbox.move_emails_to_intent_folders:
        return

    intent_label = (intent_name or "").strip()
    if not intent_label or intent_label in ("unknown", "other"):
        return

    mailbox_upn = resolve_mailbox_identifier(mailbox.mailbox)
    folder_id = get_or_create_mail_folder(mailbox_upn, intent_label)

    emails = _get_emails_for_intent(db, mailbox, intent_label)
    moved = 0
    skipped = 0
    failed = 0

    for email in emails:
        msg_id = email.provider_message_id
        if not msg_id:
            skipped += 1
            continue
        try:
            move_message_to_folder(mailbox_upn, msg_id, folder_id)
            moved += 1
        except Exception as exc:
            failed += 1
            log.warning(
                "Failed to move message email_id=%s msg_id=%s intent=%s: %s",
                email.id,
                msg_id,
                intent_label,
                exc,
            )

    log.info(
        "Intent confirm move mailbox=%s intent=%s total=%s moved=%s skipped=%s failed=%s",
        mailbox.mailbox,
        intent_label,
        len(emails),
        moved,
        skipped,
        failed,
    )


@router.get("", response_model=EmailListResponse)
def list_emails(page: int = 1, page_size: int = 50, db: Session = Depends(get_db)):
    page = max(1, page)
    page_size = max(1, min(page_size, 200))
    offset = (page - 1) * page_size

    total = db.execute(select(func.count()).select_from(EmailMessage)).scalar_one()

    emails = (
        db.execute(
            select(EmailMessage)
            .order_by(EmailMessage.created_at.desc())
            .limit(page_size)
            .offset(offset)
        )
        .scalars()
        .all()
    )

    items = [
        EmailListItem(
            id=e.id,
            mailbox=e.mailbox,  # ✅ NEW
            from_email=e.from_email,
            subject=e.subject,
            status=e.status,
            received_at=e.received_at,
            extraction=_get_latest_extraction(db, e),
            feedback=_get_latest_feedback(db, e.id),
        )
        for e in emails
    ]

    return EmailListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/{email_id}", response_model=EmailDetail)
def get_email(email_id: str, db: Session = Depends(get_db)):
    e = db.get(EmailMessage, email_id)
    if not e:
        raise HTTPException(status_code=404, detail="Email not found")

    return EmailDetail(
        id=e.id,
        mailbox=e.mailbox,  # ✅ NEW
        from_email=e.from_email,
        subject=e.subject,
        body_raw=e.body_raw,
        body_normalized=e.body_normalized,
        status=e.status,
        created_at=e.created_at,
        extraction=_get_latest_extraction(db, e),
        feedback=_get_latest_feedback(db, e.id),
    )


@router.post("/{email_id}/feedback", response_model=EmailDetail)
def create_feedback(email_id: str, payload: FeedbackCreate, db: Session = Depends(get_db)):
    email = db.get(EmailMessage, email_id)
    if not email:
        raise HTTPException(status_code=404, detail="Email not found")

    extraction = _get_latest_extraction(db, email)
    if not extraction:
        raise HTTPException(status_code=400, detail="No extraction available for this email")

    mailbox = _get_mailbox_row(db, email)
    if not mailbox:
        raise HTTPException(status_code=400, detail="No mailbox record found for this email")

    predicted_intent = (extraction.intent or "").strip().lower()
    if payload.is_correct:
        correct_intent = (payload.correct_intent or predicted_intent).strip().lower()
    else:
        if not payload.correct_intent:
            raise HTTPException(
                status_code=400,
                detail="correct_intent is required when is_correct is false"
            )
        correct_intent = payload.correct_intent.strip().lower()

    # Option A: auto-create intent in THIS mailbox if missing
    if correct_intent and correct_intent not in ("unknown", "other"):
        normalized = _normalize_intent_name(correct_intent)

        mailbox_intents = (
            db.execute(select(Intent).where(Intent.mailbox_id == mailbox.id))
            .scalars()
            .all()
        )
        existing = next(
            (intent for intent in mailbox_intents if _normalize_intent_name(intent.name) == normalized),
            None,
        )
        if not existing:
            db.add(
                Intent(
                    mailbox_id=mailbox.id,
                    name=correct_intent,
                    description="",
                    examples=[],
                )
            )

    # Update latest extraction intent to the user-corrected label (latest run only)
    if correct_intent:
        latest_extraction = (
            db.execute(
                select(LLMExtraction)
                .join(PipelineRun, LLMExtraction.run_id == PipelineRun.id)
                .where(PipelineRun.email_id == email_id)
                .order_by(PipelineRun.created_at.desc())
                .limit(1)
            )
            .scalars()
            .first()
        )
        if latest_extraction:
            latest_extraction.intent = correct_intent

    item = ReviewFeedback(
        email_id=email_id,
        predicted_intent=predicted_intent,
        correct_intent=correct_intent,
        is_correct=payload.is_correct,
        corrected_fields=payload.corrected_fields,
        notes=payload.notes,
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    if payload.is_correct and correct_intent and mailbox:
        try:
            _ensure_folder_and_move_emails(db, mailbox, correct_intent)
        except Exception as exc:
            log.warning(
                "Failed to ensure folder/move emails mailbox=%s intent=%s: %s",
                mailbox.mailbox,
                correct_intent,
                exc,
            )

    return EmailDetail(
        id=email.id,
        mailbox=email.mailbox,  # ✅ NEW
        from_email=email.from_email,
        subject=email.subject,
        body_raw=email.body_raw,
        body_normalized=email.body_normalized,
        status=email.status,
        created_at=email.created_at,
        extraction=_get_latest_extraction(db, email),
        feedback=_get_latest_feedback(db, email.id),
    )


@router.post("/{email_id}/rerun", response_model=EmailDetail)
def rerun_extraction(email_id: str, db: Session = Depends(get_db)):
    email = db.get(EmailMessage, email_id)
    if not email:
        raise HTTPException(status_code=404, detail="Email not found")

    mailbox = _get_mailbox_row(db, email)

    mode = mailbox.mode if mailbox else "OBSERVE"
    mailbox_id = mailbox.id if mailbox else None

    run_intent_pipeline(
        db=db,
        email=email,
        mode=mode,
        mailbox_id=mailbox_id,
    )

    return EmailDetail(
        id=email.id,
        mailbox=email.mailbox,  # ✅ NEW
        from_email=email.from_email,
        subject=email.subject,
        body_raw=email.body_raw,
        body_normalized=email.body_normalized,
        status=email.status,
        created_at=email.created_at,
        extraction=_get_latest_extraction(db, email),
        feedback=_get_latest_feedback(db, email.id),
    )
