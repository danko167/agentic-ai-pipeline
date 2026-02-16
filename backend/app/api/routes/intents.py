from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy import select, func, and_, or_, update
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db.models import Intent, M365Mailbox, M365MailboxIntentFieldConfig, LLMExtraction, PipelineRun, EmailMessage
from app.intent.parsing import _normalize_intent_name
from app.schemas.intent import IntentItem, IntentCreate, IntentUpdate, IntentReassign

router = APIRouter(prefix="/api/intents", tags=["intents"])


def _extract_field_names(field_config: list[dict] | None) -> list[str]:
    if not field_config:
        return []

    names = []
    for field in field_config:
        if not isinstance(field, dict):
            continue
        status = str(field.get("status") or "").strip().lower()
        if status == "suggested":
            continue
        name = str(field.get("name") or "").strip()
        if name:
            names.append(name)
    return sorted(set(names))


def to_intent_item(i: Intent, mailbox_str: str, field_names: list[str] | None = None) -> IntentItem:
    names = field_names or []
    return IntentItem(
        id=i.id,
        mailbox_id=i.mailbox_id,
        mailbox=mailbox_str,
        name=i.name,
        description=i.description or "",
        examples=i.examples or [],
        field_count=len(names),
        field_names=names,
        created_at=i.created_at,
        updated_at=i.updated_at,
    )


@router.get("", response_model=list[IntentItem])
def list_intents(
    mailbox_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Intent, M365Mailbox.mailbox)
        .join(M365Mailbox, M365Mailbox.id == Intent.mailbox_id)
        .order_by(M365Mailbox.mailbox.asc(), Intent.name.asc())
    )

    if mailbox_id:
        stmt = stmt.where(Intent.mailbox_id == mailbox_id)

    rows = db.execute(stmt).all()
    intents = [i for (i, _mb) in rows]
    intent_ids = [i.id for i in intents]

    field_rows = (
        db.execute(
            select(M365MailboxIntentFieldConfig)
            .where(M365MailboxIntentFieldConfig.intent_id.in_(intent_ids))
        )
        .scalars()
        .all()
        if intent_ids
        else []
    )
    field_config_by_intent = {
        row.intent_id: _extract_field_names(row.field_config)
        for row in field_rows
    }

    return [
        to_intent_item(i, mb, field_config_by_intent.get(i.id, []))
        for (i, mb) in rows
    ]


@router.post("", response_model=IntentItem)
def create_intent(payload: IntentCreate, db: Session = Depends(get_db)):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Name is required")

    mailbox = db.get(M365Mailbox, payload.mailbox_id)
    if not mailbox:
        raise HTTPException(status_code=404, detail="Mailbox not found")

    existing = db.execute(
        select(Intent).where(
            and_(Intent.mailbox_id == payload.mailbox_id, Intent.name == name)
        )
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="Intent already exists in this mailbox")

    item = Intent(
        mailbox_id=payload.mailbox_id,
        name=name,
        description=payload.description.strip(),
        examples=payload.examples,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return to_intent_item(item, mailbox.mailbox, [])


@router.patch("/{intent_id}", response_model=IntentItem)
def update_intent(intent_id: str, payload: IntentUpdate, db: Session = Depends(get_db)):
    item = db.get(Intent, intent_id)
    if not item:
        raise HTTPException(status_code=404, detail="Intent not found")

    mailbox = db.get(M365Mailbox, item.mailbox_id)
    mailbox_str = mailbox.mailbox if mailbox else ""

    if payload.name is not None:
        name = payload.name.strip()
        if not name:
            raise HTTPException(status_code=400, detail="Name is required")

        if name != item.name:
            existing = db.execute(
                select(Intent).where(
                    and_(Intent.mailbox_id == item.mailbox_id, Intent.name == name)
                )
            ).scalar_one_or_none()
            if existing:
                raise HTTPException(status_code=409, detail="Intent already exists in this mailbox")
            item.name = name

    if payload.description is not None:
        item.description = payload.description.strip()

    if payload.examples is not None:
        item.examples = payload.examples

    db.commit()
    db.refresh(item)
    return to_intent_item(item, mailbox_str, [])


@router.post("/{intent_id}/reassign")
def reassign_intent(intent_id: str, payload: IntentReassign, db: Session = Depends(get_db)):
    source = db.get(Intent, intent_id)
    if not source:
        raise HTTPException(status_code=404, detail="Intent not found")

    target = db.get(Intent, payload.replacement_intent_id)
    if not target:
        raise HTTPException(status_code=404, detail="Replacement intent not found")

    if target.id == source.id:
        raise HTTPException(status_code=400, detail="Replacement intent must differ")

    # Must stay in same mailbox for Option A
    if target.mailbox_id != source.mailbox_id:
        raise HTTPException(status_code=400, detail="Replacement intent must be in the same mailbox")

    mailbox = db.get(M365Mailbox, source.mailbox_id)
    if not mailbox:
        raise HTTPException(status_code=404, detail="Mailbox not found")

    source_norm = _normalize_intent_name(source.name)

    # latest run per email (same as before)
    latest_run_subq = (
        select(
            PipelineRun.email_id.label("email_id"),
            func.max(PipelineRun.created_at).label("max_created"),
        )
        .group_by(PipelineRun.email_id)
        .subquery()
    )

    latest_runs = (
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

    # Restrict to emails that belong to the mailbox of the source intent
    mailbox_latest_runs = (
        select(PipelineRun.id)
        .join(EmailMessage, EmailMessage.id == PipelineRun.email_id)
        .where(PipelineRun.id.in_(select(latest_runs.c.run_id)))
        .where(EmailMessage.mailbox == mailbox.mailbox)
        .subquery()
    )

    stmt = (
        update(LLMExtraction)
        .where(LLMExtraction.run_id.in_(select(mailbox_latest_runs.c.id)))
        .where(or_(LLMExtraction.intent == source.name, LLMExtraction.intent == source_norm))
        .values(intent=target.name)
    )

    res = db.execute(stmt)
    db.commit()
    return {"updated": int(res.rowcount or 0)}


@router.delete("/{intent_id}")
def delete_intent(intent_id: str, db: Session = Depends(get_db)):
    item = db.get(Intent, intent_id)
    if not item:
        raise HTTPException(status_code=404, detail="Intent not found")

    mailbox = db.get(M365Mailbox, item.mailbox_id)
    if not mailbox:
        raise HTTPException(status_code=404, detail="Mailbox not found")

    normalized = _normalize_intent_name(item.name)

    # Only set to unknown for emails in THIS mailbox
    run_ids_subq = (
        select(PipelineRun.id)
        .join(EmailMessage, EmailMessage.id == PipelineRun.email_id)
        .where(EmailMessage.mailbox == mailbox.mailbox)
        .subquery()
    )

    db.query(LLMExtraction).filter(
        LLMExtraction.run_id.in_(select(run_ids_subq.c.id)),
        (LLMExtraction.intent == item.name) | (LLMExtraction.intent == normalized),
    ).update({"intent": "unknown"}, synchronize_session=False)

    db.query(M365MailboxIntentFieldConfig).filter(
        M365MailboxIntentFieldConfig.intent_id == intent_id
    ).delete(synchronize_session=False)

    db.delete(item)
    db.commit()
    return {"deleted": intent_id}
