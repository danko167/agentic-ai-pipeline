from fastapi import APIRouter, Request, Response
import json
import logging
import hashlib

from app.queue.azure import queue
from app.db.session import SessionLocal
from app.db.models import M365Subscription, M365WebhookEvent
from app.core.config import settings
from app.integrations.m365.utils import mailbox_from_resource
from sqlalchemy.exc import IntegrityError

router = APIRouter()
log = logging.getLogger("webhook.m365")


def _maybe_validation_response(validation_token: str | None):
    """
    Graph subscription validation calls your endpoint with ?validationToken=...
    It may use GET or POST depending on tooling/proxies.
    Must respond 200 OK with the token as plain text.
    """
    if validation_token:
        return Response(content=validation_token, media_type="text/plain")
    return None


def _build_idempotency_key(notification: dict) -> tuple[str, str | None]:
    subscription_id = (notification.get("subscriptionId") or "").strip()
    notification_id = (notification.get("id") or "").strip() or None

    if subscription_id and notification_id:
        return f"{subscription_id}:{notification_id}", notification_id

    stable = json.dumps(notification, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(stable.encode("utf-8")).hexdigest(), notification_id


@router.get("/webhooks/m365")
async def webhook_validation_get(validationToken: str | None = None):
    resp = _maybe_validation_response(validationToken)
    if resp:
        return resp
    return Response(status_code=400, content="Missing validationToken")


@router.post("/webhooks/m365")
async def webhook_notifications_post(request: Request, validationToken: str | None = None):
    # 1) Validation handshake (Graph)
    resp = _maybe_validation_response(validationToken)
    if resp:
        return resp

    # 2) Normal notifications payload
    try:
        payload = await request.json()
    except Exception:
        # Graph can send empty body in some edge cases; never 500
        log.warning("Webhook POST without JSON body")
        return {"ok": True, "enqueued": 0}

    notifications = payload.get("value")
    if not isinstance(notifications, list):
        log.warning("Webhook payload missing 'value' list")
        return {"ok": True, "enqueued": 0}

    enqueued = 0

    db = SessionLocal()
    try:
        for n in notifications:
            if not isinstance(n, dict):
                log.warning("Webhook notification is not an object")
                continue

            if settings.M365_CLIENT_STATE:
                client_state = n.get("clientState")
                if client_state != settings.M365_CLIENT_STATE:
                    log.warning("Webhook clientState mismatch; dropping notification")
                    continue

            subscription_id = (n.get("subscriptionId") or "").strip()
            resource = (n.get("resource") or "").strip()
            if not subscription_id or not resource:
                log.warning("Webhook missing subscriptionId or resource")
                continue

            idempotency_key, notification_id = _build_idempotency_key(n)
            try:
                db.add(
                    M365WebhookEvent(
                        subscription_id=subscription_id,
                        notification_id=notification_id,
                        resource=resource,
                        idempotency_key=idempotency_key,
                    )
                )
                db.commit()
            except IntegrityError:
                db.rollback()
                log.info("Duplicate webhook notification skipped")
                continue

            mailbox = None
            sub = (
                db.query(M365Subscription)
                .filter(M365Subscription.subscription_id == subscription_id)
                .one_or_none()
            )
            if sub and sub.mailbox:
                mailbox = sub.mailbox

            if not mailbox:
                mailbox = mailbox_from_resource(resource)
            if not mailbox:
                log.warning("Webhook missing mailbox for resource=%s", resource)
                continue

            queue.enqueue(
                {
                    "type": "process_m365_notification",
                    "resource": resource,
                    "mailbox": mailbox,
                    "notification": n,
                    "idempotency_key": idempotency_key,
                }
            )
            enqueued += 1
    finally:
        db.close()

    log.info("Received=%s enqueued=%s", len(notifications), enqueued)
    return {"ok": True, "enqueued": enqueued}
