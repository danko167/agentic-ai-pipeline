from pydantic import BaseModel
from typing import Optional


class SettingsItem(BaseModel):
    storage_location: Optional[str] = None
    m365_sync_lookback_hours: Optional[int] = None


class SettingsUpdate(BaseModel):
    storage_location: Optional[str] = None
    m365_sync_lookback_hours: Optional[int] = None
