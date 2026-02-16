from pydantic import BaseModel, ConfigDict
from datetime import datetime
from typing import Optional


class M365SubscriptionItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    subscription_id: str
    mailbox: Optional[str] = None
    resource: str
    change_type: str
    notification_url: str
    expiration_utc: datetime
    client_state: Optional[str] = None


class M365SubscriptionCreate(BaseModel):
    mailbox: Optional[str] = None


class M365MailboxItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    mailbox: str
    mode: str
    export_format: str
    move_emails_to_intent_folders: bool
    auto_reply_enabled: bool
    created_at: datetime


class M365MailboxCreate(BaseModel):
    mailbox: str


class M365MailboxModeUpdate(BaseModel):
    mode: str


class M365MailboxExportFormatUpdate(BaseModel):
    export_format: str


class M365MailboxMoveEmailsUpdate(BaseModel):
    move_emails_to_intent_folders: bool


class M365MailboxAutoReplyUpdate(BaseModel):
    auto_reply_enabled: bool


class M365MailboxIntentFieldConfigItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    mailbox_id: str
    intent_id: str
    field_config: list[dict]
    created_at: datetime
    updated_at: datetime


class M365MailboxIntentFieldConfigUpdate(BaseModel):
    field_config: list[dict]


class M365SyncRequest(BaseModel):
    lookback_hours: Optional[int] = None
    mailbox_id: Optional[str] = None


class M365SyncResponse(BaseModel):
    enqueued_total: int
    per_mailbox: dict[str, int]
