from pydantic import BaseModel, ConfigDict
from datetime import datetime
from typing import Optional


class ExtractionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    intent: str
    confidence: int
    fields: dict
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    config: Optional["ExtractionConfigSummary"] = None


class ExtractionConfigSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source: str
    field_count: int
    field_names: list[str]
    intent_id: Optional[str] = None
    mailbox_id: Optional[str] = None


class FeedbackSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    is_correct: bool
    predicted_intent: str
    correct_intent: str
    created_at: datetime


class EmailListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    mailbox: str
    from_email: str
    subject: str
    status: str
    received_at: Optional[datetime]
    extraction: Optional[ExtractionSummary] = None
    feedback: Optional[FeedbackSummary] = None


class EmailListResponse(BaseModel):
    items: list[EmailListItem]
    total: int
    page: int
    page_size: int


class EmailDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    mailbox: str
    from_email: str
    subject: str
    body_raw: str
    body_normalized: str
    status: str
    created_at: datetime
    extraction: Optional[ExtractionSummary] = None
    feedback: Optional[FeedbackSummary] = None
