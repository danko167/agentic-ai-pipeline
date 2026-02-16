from datetime import datetime
from typing import Annotated
from pydantic import BaseModel, Field, StringConstraints, ConfigDict

IntentName = Annotated[
    str,
    StringConstraints(
        min_length=1,
        max_length=32,
        pattern=r"^[a-z0-9]+(?:[ _-][a-z0-9]+)*$"
    ),
]

class IntentItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    mailbox_id: str
    mailbox: str  # convenience display
    name: str
    description: str
    examples: list[str]
    field_count: int
    field_names: list[str]
    created_at: datetime
    updated_at: datetime

class IntentCreate(BaseModel):
    mailbox_id: str
    name: IntentName
    description: str = ""
    examples: list[str] = Field(default_factory=list)

class IntentUpdate(BaseModel):
    name: IntentName | None = None
    description: str | None = None
    examples: list[str] | None = None

class IntentReassign(BaseModel):
    replacement_intent_id: str
