from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict


class FeedbackCreate(BaseModel):
    is_correct: bool
    correct_intent: Optional[str] = None
    corrected_fields: dict = Field(default_factory=dict)
    notes: Optional[str] = None


class FeedbackItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    email_id: str
    predicted_intent: str
    correct_intent: str
    is_correct: bool
    corrected_fields: dict
    notes: Optional[str]
    created_at: datetime
