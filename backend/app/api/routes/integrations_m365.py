from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.m365.subscriptions import create_mail_subscription, list_subscriptions, delete_subscription
from app.core.config import settings
from workers.m365_sync import sync_missed_emails
from app.schemas.m365 import (
    M365SubscriptionItem,
    M365SubscriptionCreate,
    M365MailboxItem,
    M365MailboxCreate,
    M365MailboxModeUpdate,
    M365MailboxExportFormatUpdate,
    M365MailboxMoveEmailsUpdate,
    M365MailboxAutoReplyUpdate,
    M365MailboxIntentFieldConfigItem,
    M365MailboxIntentFieldConfigUpdate,
    M365SyncRequest,
    M365SyncResponse,
)
from app.db.session import get_db
from app.db.models import M365Mailbox, M365MailboxIntentFieldConfig, Intent, Setting

router = APIRouter(prefix="/api/integrations/m365", tags=["m365"])


@router.post("/subscriptions", response_model=M365SubscriptionItem)
def create_subscription(payload: M365SubscriptionCreate, db: Session = Depends(get_db)):
    mailbox = payload.mailbox

    if not mailbox:
        raise HTTPException(status_code=400, detail="Mailbox is required")

    exists = db.execute(
        select(M365Mailbox).where(M365Mailbox.mailbox == mailbox)
    ).scalar_one_or_none()
    if not exists:
        db.add(M365Mailbox(mailbox=mailbox))
        db.commit()

    try:
        return create_mail_subscription(mailbox)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/subscriptions", response_model=list[M365SubscriptionItem])
def get_subscriptions():
    try:
        return list_subscriptions()
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/sync", response_model=M365SyncResponse)
def sync_mailboxes(payload: M365SyncRequest, db: Session = Depends(get_db)):
    lookback_hours = payload.lookback_hours
    mailbox_filter = None

    if payload.mailbox_id:
        mailbox_row = db.get(M365Mailbox, payload.mailbox_id)
        if not mailbox_row:
            raise HTTPException(status_code=404, detail="Mailbox not found")
        mailbox_filter = mailbox_row.mailbox

    if lookback_hours is None:
        setting_row = db.get(Setting, "m365_sync_lookback_hours")
        if setting_row and setting_row.value:
            try:
                lookback_hours = int(setting_row.value)
            except ValueError:
                lookback_hours = None

    if lookback_hours is None:
        lookback_hours = settings.SUBSCRIPTION_SYNC_LOOKBACK_HOURS

    if lookback_hours < 1 or lookback_hours > 48:
        raise HTTPException(status_code=400, detail="lookback_hours must be between 1 and 48")

    return sync_missed_emails(lookback_hours=lookback_hours, mailbox_filter=mailbox_filter)


@router.delete("/subscriptions/{subscription_id}")
def remove_subscription(subscription_id: str):
    try:
        delete_subscription(subscription_id)
        return {"deleted": subscription_id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/mailboxes", response_model=list[M365MailboxItem])
def list_mailboxes(db: Session = Depends(get_db)):
    items = db.execute(select(M365Mailbox).order_by(M365Mailbox.mailbox.asc())).scalars().all()
    return [M365MailboxItem.model_validate(m) for m in items]


@router.post("/mailboxes", response_model=M365MailboxItem)
def create_mailbox(payload: M365MailboxCreate, db: Session = Depends(get_db)):
    mailbox = payload.mailbox.strip()
    if not mailbox:
        raise HTTPException(status_code=400, detail="Mailbox is required")

    existing = db.execute(
        select(M365Mailbox).where(M365Mailbox.mailbox == mailbox)
    ).scalar_one_or_none()
    if existing:
        return M365MailboxItem.model_validate(existing)

    item = M365Mailbox(mailbox=mailbox)
    db.add(item)
    db.commit()
    db.refresh(item)
    return M365MailboxItem.model_validate(item)


@router.delete("/mailboxes/{mailbox_id}")
def delete_mailbox(mailbox_id: str, db: Session = Depends(get_db)):
    item = db.get(M365Mailbox, mailbox_id)
    if not item:
        raise HTTPException(status_code=404, detail="Mailbox not found")
    db.delete(item)
    db.commit()
    return {"deleted": mailbox_id}


@router.patch("/mailboxes/{mailbox_id}/mode", response_model=M365MailboxItem)
def update_mailbox_mode(mailbox_id: str, payload: M365MailboxModeUpdate, db: Session = Depends(get_db)):
    mode = payload.mode.strip().upper()
    if mode not in ("OBSERVE", "ACTIVE"):
        raise HTTPException(status_code=400, detail="Mode must be OBSERVE or ACTIVE")

    if mode == "ACTIVE":
        storage_row = db.get(Setting, "storage_location")
        storage_value = storage_row.value.strip() if storage_row and storage_row.value else ""
        if not storage_value:
            raise HTTPException(
                status_code=400,
                detail="Set a storage location in Settings before enabling ACTIVE mode",
            )

    item = db.get(M365Mailbox, mailbox_id)
    if not item:
        raise HTTPException(status_code=404, detail="Mailbox not found")
    item.mode = mode
    db.commit()
    db.refresh(item)
    return M365MailboxItem.model_validate(item)


@router.patch("/mailboxes/{mailbox_id}/export-format", response_model=M365MailboxItem)
def update_mailbox_export_format(
    mailbox_id: str,
    payload: M365MailboxExportFormatUpdate,
    db: Session = Depends(get_db),
):
    export_format = payload.export_format.strip().lower()
    if export_format not in ("csv", "xlsx", "json"):
        raise HTTPException(status_code=400, detail="export_format must be csv, xlsx, or json")

    item = db.get(M365Mailbox, mailbox_id)
    if not item:
        raise HTTPException(status_code=404, detail="Mailbox not found")

    item.export_format = export_format
    db.commit()
    db.refresh(item)
    return M365MailboxItem.model_validate(item)


@router.patch("/mailboxes/{mailbox_id}/move-intent-folders", response_model=M365MailboxItem)
def update_mailbox_move_emails(
    mailbox_id: str,
    payload: M365MailboxMoveEmailsUpdate,
    db: Session = Depends(get_db),
):
    item = db.get(M365Mailbox, mailbox_id)
    if not item:
        raise HTTPException(status_code=404, detail="Mailbox not found")

    item.move_emails_to_intent_folders = bool(payload.move_emails_to_intent_folders)
    db.commit()
    db.refresh(item)
    return M365MailboxItem.model_validate(item)


@router.patch("/mailboxes/{mailbox_id}/auto-reply", response_model=M365MailboxItem)
def update_mailbox_auto_reply(
    mailbox_id: str,
    payload: M365MailboxAutoReplyUpdate,
    db: Session = Depends(get_db),
):
    item = db.get(M365Mailbox, mailbox_id)
    if not item:
        raise HTTPException(status_code=404, detail="Mailbox not found")

    item.auto_reply_enabled = bool(payload.auto_reply_enabled)
    db.commit()
    db.refresh(item)
    return M365MailboxItem.model_validate(item)


@router.get(
    "/mailboxes/{mailbox_id}/intents/{intent_id}/fields",
    response_model=M365MailboxIntentFieldConfigItem,
)
def get_mailbox_intent_fields(mailbox_id: str, intent_id: str, db: Session = Depends(get_db)):
    mailbox = db.get(M365Mailbox, mailbox_id)
    if not mailbox:
        raise HTTPException(status_code=404, detail="Mailbox not found")

    intent = db.get(Intent, intent_id)
    if not intent:
        raise HTTPException(status_code=404, detail="Intent not found")

    row = db.execute(
        select(M365MailboxIntentFieldConfig)
        .where(M365MailboxIntentFieldConfig.mailbox_id == mailbox_id)
        .where(M365MailboxIntentFieldConfig.intent_id == intent_id)
    ).scalar_one_or_none()

    if row:
        return M365MailboxIntentFieldConfigItem.model_validate(row)

    return M365MailboxIntentFieldConfigItem(
        id="",
        mailbox_id=mailbox_id,
        intent_id=intent_id,
        field_config=[],
        created_at=mailbox.created_at,
        updated_at=mailbox.created_at,
    )


@router.patch(
    "/mailboxes/{mailbox_id}/intents/{intent_id}/fields",
    response_model=M365MailboxIntentFieldConfigItem,
)
def update_mailbox_intent_fields(
    mailbox_id: str,
    intent_id: str,
    payload: M365MailboxIntentFieldConfigUpdate,
    db: Session = Depends(get_db),
):
    mailbox = db.get(M365Mailbox, mailbox_id)
    if not mailbox:
        raise HTTPException(status_code=404, detail="Mailbox not found")

    intent = db.get(Intent, intent_id)
    if not intent:
        raise HTTPException(status_code=404, detail="Intent not found")

    row = db.execute(
        select(M365MailboxIntentFieldConfig)
        .where(M365MailboxIntentFieldConfig.mailbox_id == mailbox_id)
        .where(M365MailboxIntentFieldConfig.intent_id == intent_id)
    ).scalar_one_or_none()

    if not row:
        row = M365MailboxIntentFieldConfig(
            mailbox_id=mailbox_id,
            intent_id=intent_id,
            field_config=payload.field_config,
        )
        db.add(row)
    else:
        row.field_config = payload.field_config

    db.commit()
    db.refresh(row)
    return M365MailboxIntentFieldConfigItem.model_validate(row)