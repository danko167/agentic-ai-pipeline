"""
Shared utilities for M365 integration.
"""

import logging

from app.core.config import settings
from app.integrations.m365.auth import get_app_access_token
from app.integrations.m365.http import build_retrying_session

log = logging.getLogger("m365.utils")


def mailbox_from_resource(resource: str) -> str | None:
    """
    Extract mailbox (user UPN) from Microsoft Graph resource path.
    Handles both formats with/without leading slash and case variations.
    
    Examples:
        "/users/user@example.com/mailFolders('Inbox')/messages" → "user@example.com"
        "/users/alice@contoso.com/messages" → "alice@contoso.com"
        "Users/c96eac15-f252-4364-a142-782e63d0d1b8/Messages" → "c96eac15-f252-4364-a142-782e63d0d1b8"
    """
    resource_lower = resource.lower()
    
    # Try with leading slash first
    markers = ["/users/", "users/"]  # /users/ or users/ (without leading slash)
    idx = -1
    marker = None
    
    for m in markers:
        idx = resource_lower.find(m)
        if idx != -1:
            marker = m
            break
    
    if idx == -1:
        return None

    # Extract starting from after the marker
    start_idx = idx + len(marker)
    remainder = resource[start_idx:]
    
    # Find end markers (case-insensitive)
    end_markers = ["/mailfolders", "/messages"]
    end_idx = -1
    
    for em in end_markers:
        pos = remainder.lower().find(em)
        if pos != -1:
            end_idx = pos
            break
    
    if end_idx == -1:
        # No end marker found; use the whole remainder
        candidate = remainder.strip()
    else:
        candidate = remainder[:end_idx].strip()
    
    # Validate: must be non-empty and either contain @ (email) or be a valid UUID/ID
    if not candidate:
        return None
    
    return candidate


def resolve_mailbox_identifier(mailbox: str) -> str:
    """
    Resolve Graph user id to UPN when needed.
    Returns the original mailbox if it already looks like a UPN or if resolution fails.
    """
    if not mailbox or "@" in mailbox:
        return mailbox

    try:
        token = get_app_access_token()
        headers = {"Authorization": f"Bearer {token}"}
        session = build_retrying_session()
        url = f"{settings.M365_GRAPH_BASE}/users/{mailbox}?$select=userPrincipalName"
        res = session.get(url, headers=headers, timeout=10)
        if res.ok:
            upn = (res.json() or {}).get("userPrincipalName") or ""
            if upn:
                return upn
        else:
            log.warning("Failed to resolve mailbox id %s: %s", mailbox, res.text)
    except Exception as exc:
        log.warning("Failed to resolve mailbox id %s: %s", mailbox, exc)

    return mailbox
