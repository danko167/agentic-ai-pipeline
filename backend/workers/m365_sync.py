import logging
from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.db.session import SessionLocal
from app.db.models import EmailMessage
from app.queue.azure import queue
from app.integrations.m365.subscriptions import list_subscriptions
from app.integrations.m365.sync import list_inbox_messages, get_missing_message_ids
from app.integrations.m365.utils import mailbox_from_resource, resolve_mailbox_identifier

log = logging.getLogger("worker.sync")


def sync_missed_emails(
    lookback_hours: int | None = None,
    mailbox_filter: str | None = None,
) -> dict:
    """
    Sync inbox messages that may have been missed due to webhook gaps.
    Queries inbox for recent messages per subscribed mailbox.
    """
    try:
        subs = list_subscriptions()
    except Exception:
        log.exception("Failed to list subscriptions for sync")
        return {"enqueued_total": 0, "per_mailbox": {}}

    effective_lookback = lookback_hours or settings.SUBSCRIPTION_SYNC_LOOKBACK_HOURS
    since = datetime.now(timezone.utc) - timedelta(hours=effective_lookback)
    per_mailbox: dict[str, int] = {}

    for sub in subs:
        # Try explicit mailbox field first, then extract from resource
        mailbox = sub.get("mailbox") or mailbox_from_resource(sub.get("resource") or "")
        if not mailbox:
            continue

        resolved_mailbox = resolve_mailbox_identifier(mailbox)
        if resolved_mailbox != mailbox:
            log.info("Resolved mailbox id %s -> %s", mailbox, resolved_mailbox)
            mailbox = resolved_mailbox

        if mailbox_filter and mailbox.lower() != mailbox_filter.lower():
            continue

        try:
            inbox_messages = list_inbox_messages(
                user_upn=mailbox,
                top=100,
                received_since=since,
            )
            if not inbox_messages:
                continue

            db = SessionLocal()
            try:
                existing_ids = {
                    e.provider_message_id
                    for e in db.query(EmailMessage.provider_message_id)
                    .filter(EmailMessage.provider == "m365")
                    .filter(EmailMessage.mailbox == mailbox)
                    .all()
                }
            finally:
                db.close()

            missing_ids = get_missing_message_ids(inbox_messages, existing_ids)
            for msg_id in missing_ids:
                queue.enqueue(
                    {
                        "type": "process_m365_notification",
                        "resource": f"users/{mailbox}/messages/{msg_id}",
                        "mailbox": mailbox,
                        "notification": {},
                    }
                )

            if missing_ids:
                log.info("Synced %d missing emails for %s", len(missing_ids), mailbox)
                per_mailbox[mailbox] = len(missing_ids)
        except Exception:
            log.exception("Failed to sync missing emails for %s", mailbox)

    return {"enqueued_total": sum(per_mailbox.values()), "per_mailbox": per_mailbox}
