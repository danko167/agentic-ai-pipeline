"""
Email sync utilities for backfilling missed messages.

When subscriptions expire, webhook notifications are missed.
This module provides tools to sync inbox messages with the database.
"""

import logging
from datetime import datetime, timezone
from typing import Optional

from app.core.config import settings
from app.integrations.m365.auth import get_app_access_token
from app.integrations.m365.http import build_retrying_session

log = logging.getLogger("m365.sync")


def list_inbox_messages(
    user_upn: str,
    top: int = 50,
    received_since: Optional[datetime] = None,
) -> list[dict]:
    """
    List messages from user's inbox using Graph API.
    
    Args:
        user_upn: User principal name (email)
        top: Max messages to return
        received_since: Only return messages received after this time
    
    Returns:
        List of message objects with id, subject, from, receivedDateTime, etc.
    """
    token = get_app_access_token()
    headers = {"Authorization": f"Bearer {token}"}

    url = f"{settings.M365_GRAPH_BASE}/users/{user_upn}/mailFolders/Inbox/messages"
    params = {
        "$top": top,
        "$select": "id,internetMessageId,subject,from,receivedDateTime,body",
        "$orderby": "receivedDateTime desc",
    }

    # Graph expects UTC timestamps with Z suffix in filters
    if received_since:
        since_utc = (
            received_since.astimezone(timezone.utc)
            if received_since.tzinfo
            else received_since.replace(tzinfo=timezone.utc)
        )
        iso_time = since_utc.replace(microsecond=0).isoformat().replace("+00:00", "Z")
        params["$filter"] = f"receivedDateTime ge {iso_time}"

    session = build_retrying_session()
    r = session.get(url, headers=headers, params=params, timeout=30)
    r.raise_for_status()

    data = r.json()
    return data.get("value", [])


def get_missing_message_ids(inbox_messages: list[dict], db_message_ids: set[str]) -> list[str]:
    """
    Compare inbox messages with database and return IDs of missing messages.
    
    Args:
        inbox_messages: List of message dicts from Graph API
        db_message_ids: Set of provider_message_id strings already in DB
    
    Returns:
        List of message IDs that are in inbox but not in database
    """
    missing = []
    for msg in inbox_messages:
        msg_id = msg.get("id")
        if msg_id and msg_id not in db_message_ids:
            missing.append(msg_id)
    return missing


# Example usage (to be called manually or via endpoint):
# from app.integrations.m365.sync import list_inbox_messages, get_missing_message_ids
# from app.db.session import SessionLocal
# from app.db.models import EmailMessage
# from app.queue.azure import queue
#
# messages = list_inbox_messages("user@example.com", top=100)
# db = SessionLocal()
# existing = {e.provider_message_id for e in db.query(EmailMessage.provider_message_id).all()}
# missing_ids = get_missing_message_ids(messages, existing)
#
# # Enqueue missing messages for processing
# for msg_id in missing_ids:
#     queue.enqueue({
#         "type": "process_m365_notification",
#         "resource": f"users/user@example.com/messages/{msg_id}",
#         "mailbox": "user@example.com",
#         "notification": {}
#     })
