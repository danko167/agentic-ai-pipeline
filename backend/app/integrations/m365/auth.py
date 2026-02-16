"""
Microsoft Graph authentication (client credentials flow) using MSAL.

This module provides a function to obtain an app-only access token for Microsoft Graph
using the OAuth 2.0 client credentials grant.

- Reuses a single MSAL client instance (no rebuild per call)
- Uses an in-memory token cache to avoid unnecessary calls to Azure AD
- Produces clearer errors without leaking secrets
- Centralizes configuration and validation
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import msal

from app.core.config import settings


# Microsoft Graph scope for client-credentials flow:
# ".default" means "use the app permissions granted to this application in Azure AD".
GRAPH_SCOPE = "https://graph.microsoft.com/.default"


@dataclass(frozen=True)
class M365AppAuthConfig:
    tenant_id: str
    client_id: str
    client_secret: str

    @property
    def authority(self) -> str:
        return f"https://login.microsoftonline.com/{self.tenant_id}"


def _load_config() -> M365AppAuthConfig:
    """
    Load and validate M365 auth configuration from settings.
    """
    missing = [
        name
        for name, value in (
            ("M365_TENANT_ID", settings.M365_TENANT_ID),
            ("M365_CLIENT_ID", settings.M365_CLIENT_ID),
            ("M365_CLIENT_SECRET", settings.M365_CLIENT_SECRET),
        )
        if not value
    ]
    if missing:
        raise RuntimeError(f"Missing {', '.join(missing)} in .env / settings")

    return M365AppAuthConfig(
        tenant_id=settings.M365_TENANT_ID,
        client_id=settings.M365_CLIENT_ID,
        client_secret=settings.M365_CLIENT_SECRET,
    )


# ---- MSAL client + token cache (module-level singletons) --------------------

_config: Optional[M365AppAuthConfig] = None
_token_cache = msal.TokenCache()
_msal_app: Optional[msal.ConfidentialClientApplication] = None


def _get_msal_app() -> msal.ConfidentialClientApplication:
    """
    Lazily initialize and reuse the MSAL ConfidentialClientApplication.

    Reuse matters:
    - MSAL token cache is attached to the instance
    - Avoids rebuilding objects per request
    """
    global _config, _msal_app

    if _msal_app is not None:
        return _msal_app

    _config = _load_config()
    _msal_app = msal.ConfidentialClientApplication(
        client_id=_config.client_id,
        client_credential=_config.client_secret,
        authority=_config.authority,
        token_cache=_token_cache,
    )
    return _msal_app


# ---- Public API ------------------------------------------------------------

def get_app_access_token() -> str:
    """
    Return a valid app-only access token for Microsoft Graph.

    Uses the client credentials flow:
    - First tries the MSAL cache (silent)
    - Falls back to requesting a new token from Azure AD

    Raises:
        RuntimeError: if token acquisition fails.
    """
    app = _get_msal_app()

    # 1) Try to get token silently from cache (fast, no network)
    result = app.acquire_token_silent(scopes=[GRAPH_SCOPE], account=None)

    # 2) If cache miss / expired, request from Azure AD
    if not result:
        result = app.acquire_token_for_client(scopes=[GRAPH_SCOPE])

    access_token = result.get("access_token")
    if access_token:
        return access_token

    # MSAL typically returns: error, error_description, correlation_id, etc.
    error = result.get("error") or "unknown_error"
    desc = result.get("error_description") or str(result)

    # Don't ever include secrets in errors; this doesn't, but keep it a habit.
    raise RuntimeError(f"Failed to acquire Graph token ({error}): {desc}")
