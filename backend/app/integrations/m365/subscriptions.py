from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.integrations.m365.auth import get_app_access_token
from app.integrations.m365.http import build_retrying_session
from app.integrations.m365.utils import mailbox_from_resource


def _parse_dt(dt: str) -> datetime:
    # Graph returns Z sometimes
    return datetime.fromisoformat(dt.replace("Z", "+00:00"))


def create_mail_subscription(mailbox: str):
    token = get_app_access_token()
    expiration = datetime.now(timezone.utc) + timedelta(hours=8)

    payload = {
        "changeType": "created",
        "notificationUrl": f"{settings.PUBLIC_BASE_URL}/webhooks/m365",
        "resource": f"/users/{mailbox}/mailFolders('Inbox')/messages",
        "expirationDateTime": expiration.isoformat(),
        "clientState": settings.M365_CLIENT_STATE,
    }

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    session = build_retrying_session()
    r = session.post(
        f"{settings.M365_GRAPH_BASE}/subscriptions",
        headers=headers,
        json=payload,
        timeout=20,
    )
    if not r.ok:
        raise RuntimeError(r.text)

    s = r.json()
    return {
        "subscription_id": s["id"],
        "mailbox": mailbox,
        "resource": s["resource"],
        "change_type": s["changeType"],
        "notification_url": s["notificationUrl"],
        "expiration_utc": _parse_dt(s["expirationDateTime"]),
        "client_state": s.get("clientState"),
    }


def list_subscriptions():
    token = get_app_access_token()
    headers = {"Authorization": f"Bearer {token}"}
    session = build_retrying_session()
    r = session.get(f"{settings.M365_GRAPH_BASE}/subscriptions", headers=headers, timeout=20)
    if not r.ok:
        raise RuntimeError(r.text)

    data = r.json()
    items = data.get("value", []) or []

    subscriptions = []
    for s in items:
        resource = s["resource"]
        subscriptions.append(
            {
                "subscription_id": s["id"],
                "mailbox": mailbox_from_resource(resource),
                "resource": resource,
                "change_type": s.get("changeType", ""),
                "notification_url": s.get("notificationUrl", ""),
                "expiration_utc": _parse_dt(s["expirationDateTime"]),
                "client_state": s.get("clientState"),
            }
        )

    return subscriptions


def delete_subscription(subscription_id: str):
    token = get_app_access_token()
    headers = {"Authorization": f"Bearer {token}"}
    session = build_retrying_session()
    r = session.delete(
        f"{settings.M365_GRAPH_BASE}/subscriptions/{subscription_id}",
        headers=headers,
        timeout=20,
    )
    if r.status_code not in (204, 404):
        raise RuntimeError(r.text)


def renew_subscription(subscription_id: str) -> dict:
    """
    Renew an existing subscription by extending its expiration time.
    Returns updated subscription info.
    """
    token = get_app_access_token()
    expiration = datetime.now(timezone.utc) + timedelta(hours=8)

    payload = {
        "expirationDateTime": expiration.isoformat(),
    }

    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    session = build_retrying_session()
    r = session.patch(
        f"{settings.M365_GRAPH_BASE}/subscriptions/{subscription_id}",
        headers=headers,
        json=payload,
        timeout=20,
    )
    if not r.ok:
        raise RuntimeError(r.text)

    s = r.json()
    return {
        "subscription_id": s["id"],
        "mailbox": mailbox_from_resource(s["resource"]),
        "resource": s["resource"],
        "change_type": s["changeType"],
        "notification_url": s["notificationUrl"],
        "expiration_utc": _parse_dt(s["expirationDateTime"]),
        "client_state": s.get("clientState"),
    }
