from __future__ import annotations

import logging
import re

from app.core.config import settings
from app.integrations.m365.auth import get_app_access_token
from app.integrations.m365.http import build_retrying_session

log = logging.getLogger("m365.messages")


def get_message(user_upn: str, message_id: str) -> dict:
    """
    Fetch a message by Graph message id.
    """
    token = get_app_access_token()
    headers = {"Authorization": f"Bearer {token}"}

    # $select to keep payload small and stable
    url = (
        f"{settings.M365_GRAPH_BASE}/users/{user_upn}/messages/{message_id}"
        "?$select=id,internetMessageId,subject,from,receivedDateTime,body"
    )

    session = build_retrying_session()
    r = session.get(url, headers=headers, timeout=20)
    r.raise_for_status()
    return r.json()


def _escape_filter_value(value: str) -> str:
    return value.replace("'", "''")


def get_or_create_mail_folder(user_upn: str, display_name: str) -> str:
    token = get_app_access_token()
    headers = {"Authorization": f"Bearer {token}"}

    cleaned_name = re.sub(r"\s+", " ", (display_name or "").strip())
    if not cleaned_name:
        raise ValueError("display_name is required")

    session = build_retrying_session()
    filter_value = _escape_filter_value(cleaned_name)
    list_url = (
        f"{settings.M365_GRAPH_BASE}/users/{user_upn}/mailFolders"
        f"?$select=id,displayName&$filter=displayName eq '{filter_value}'"
    )

    res = session.get(list_url, headers=headers, timeout=20)
    res.raise_for_status()
    data = res.json() or {}
    for item in data.get("value", []) or []:
        if isinstance(item, dict) and item.get("id"):
            return item["id"]

    create_url = f"{settings.M365_GRAPH_BASE}/users/{user_upn}/mailFolders"
    payload = {"displayName": cleaned_name}
    create_res = session.post(create_url, headers=headers, json=payload, timeout=20)
    create_res.raise_for_status()
    folder = create_res.json() or {}
    folder_id = folder.get("id")
    if not folder_id:
        raise RuntimeError("Failed to create mail folder")
    return folder_id


def move_message_to_folder(user_upn: str, message_id: str, folder_id: str) -> dict:
    token = get_app_access_token()
    headers = {"Authorization": f"Bearer {token}"}

    url = f"{settings.M365_GRAPH_BASE}/users/{user_upn}/messages/{message_id}/move"
    payload = {"destinationId": folder_id}

    session = build_retrying_session()
    res = session.post(url, headers=headers, json=payload, timeout=20)
    res.raise_for_status()
    return res.json()


def send_reply_message(
    user_upn: str,
    to_address: str,
    subject: str,
    body_text: str,
    in_reply_to: str | None = None,
    references: str | None = None,
) -> dict:
    token = get_app_access_token()
    headers = {"Authorization": f"Bearer {token}"}

    msg_subject = subject.strip()
    if msg_subject and not msg_subject.lower().startswith("re:"):
        msg_subject = f"Re: {msg_subject}"

    message = {
        "subject": msg_subject or "Re: your email",
        "body": {"contentType": "Text", "content": body_text or "Thank you for your email."},
        "toRecipients": [{"emailAddress": {"address": to_address}}],
    }

    payload = {"message": message, "saveToSentItems": True}
    url = f"{settings.M365_GRAPH_BASE}/users/{user_upn}/sendMail"

    session = build_retrying_session()
    res = session.post(url, headers=headers, json=payload, timeout=20)
    if not res.ok:
        log.warning("M365 sendMail failed status=%s body=%s", res.status_code, res.text)
    res.raise_for_status()
    return {"status": res.status_code}
