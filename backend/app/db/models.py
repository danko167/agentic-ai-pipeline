from __future__ import annotations

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    String, DateTime, Text, Integer, Boolean, ForeignKey, UniqueConstraint, Index
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.sqlite import JSON as SQLITE_JSON

from app.db.base import Base

def utcnow() -> datetime:
    return datetime.now(timezone.utc)

# -----------------------
# Settings / configuration
# -----------------------

class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)

# -----------------------
# Emails
# -----------------------

class EmailMessage(Base):
    __tablename__ = "email_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    provider: Mapped[str] = mapped_column(String(30), nullable=False, default="m365")
    mailbox: Mapped[str] = mapped_column(String(320), nullable=False)

    provider_message_id: Mapped[str] = mapped_column(String(200), nullable=False)
    internet_message_id: Mapped[str | None] = mapped_column(String(300), nullable=True)

    from_email: Mapped[str] = mapped_column(String(320), nullable=False, default="")
    subject: Mapped[str] = mapped_column(Text, nullable=False, default="")
    body_raw: Mapped[str] = mapped_column(Text, nullable=False, default="")
    body_normalized: Mapped[str] = mapped_column(Text, nullable=False, default="")

    received_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="INGESTED")

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    runs: Mapped[list["PipelineRun"]] = relationship(back_populates="email", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("provider", "mailbox", "provider_message_id", name="uq_email_provider_msgid"),
        Index("ix_email_status", "status"),
        Index("ix_email_created_at", "created_at"),
    )

# -----------------------
# Pipeline runs (trace)
# -----------------------

class PipelineRun(Base):
    __tablename__ = "pipeline_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    trace_id: Mapped[str] = mapped_column(String(36), nullable=False, default=lambda: str(uuid.uuid4()))

    email_id: Mapped[str] = mapped_column(ForeignKey("email_messages.id"), nullable=False)

    mode: Mapped[str] = mapped_column(String(10), nullable=False, default="OBSERVE")  # OBSERVE | ACTIVE
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="CREATED")

    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    email: Mapped["EmailMessage"] = relationship(back_populates="runs")
    extraction: Mapped["LLMExtraction"] = relationship(back_populates="run", uselist=False, cascade="all, delete-orphan")
    validation: Mapped["ValidationResult"] = relationship(back_populates="run", uselist=False, cascade="all, delete-orphan")
    decision: Mapped["PolicyDecisionRecord"] = relationship(back_populates="run", uselist=False, cascade="all, delete-orphan")
    actions: Mapped[list["ActionExecution"]] = relationship(back_populates="run", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_run_email_id", "email_id"),
        Index("ix_run_trace_id", "trace_id"),
    )

# -----------------------
# LLM extraction (audit)
# -----------------------

class LLMExtraction(Base):
    __tablename__ = "llm_extractions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id: Mapped[str] = mapped_column(ForeignKey("pipeline_runs.id"), nullable=False, unique=True)

    model: Mapped[str] = mapped_column(String(80), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(40), nullable=False)
    prompt_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    raw_output: Mapped[str] = mapped_column(Text, nullable=False, default="")
    parsed_json: Mapped[dict] = mapped_column(SQLITE_JSON, nullable=False, default=dict)

    intent: Mapped[str] = mapped_column(String(60), nullable=False, default="unknown")

    # 0..100
    confidence_model: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    confidence_final: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Token usage
    prompt_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    run: Mapped["PipelineRun"] = relationship(back_populates="extraction")

# -----------------------
# Validation result
# -----------------------

class ValidationResult(Base):
    __tablename__ = "validation_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id: Mapped[str] = mapped_column(ForeignKey("pipeline_runs.id"), nullable=False, unique=True)

    passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # 0..100
    errors: Mapped[list[dict]] = mapped_column(SQLITE_JSON, nullable=False, default=list)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    run: Mapped["PipelineRun"] = relationship(back_populates="validation")

# -----------------------
# Policy decision
# -----------------------

class PolicyDecisionRecord(Base):
    __tablename__ = "policy_decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id: Mapped[str] = mapped_column(ForeignKey("pipeline_runs.id"), nullable=False, unique=True)

    decision: Mapped[str] = mapped_column(String(30), nullable=False, default="PLAN_ONLY")
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    planned_actions: Mapped[list[dict]] = mapped_column(SQLITE_JSON, nullable=False, default=list)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    run: Mapped["PipelineRun"] = relationship(back_populates="decision")

# -----------------------
# Action execution (idempotent)
# -----------------------

class ActionExecution(Base):
    __tablename__ = "action_executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id: Mapped[str] = mapped_column(ForeignKey("pipeline_runs.id"), nullable=False)

    action_type: Mapped[str] = mapped_column(String(60), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(200), nullable=False)

    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PLANNED")  # PLANNED/SUCCESS/FAILED/SKIPPED
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    input_payload: Mapped[dict] = mapped_column(SQLITE_JSON, nullable=False, default=dict)
    result_payload: Mapped[dict] = mapped_column(SQLITE_JSON, nullable=False, default=dict)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    run: Mapped["PipelineRun"] = relationship(back_populates="actions")

    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_action_idempotency_key"),
        Index("ix_action_run_id", "run_id"),
    )

# -----------------------
# Human feedback (observe mode)
# -----------------------

class ReviewFeedback(Base):
    __tablename__ = "review_feedback"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email_id: Mapped[str] = mapped_column(ForeignKey("email_messages.id"), nullable=False)

    predicted_intent: Mapped[str] = mapped_column(String(60), nullable=False)
    correct_intent: Mapped[str] = mapped_column(String(60), nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    corrected_fields: Mapped[dict] = mapped_column(SQLITE_JSON, nullable=False, default=dict)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    __table_args__ = (Index("ix_feedback_email_id", "email_id"),)


class M365Subscription(Base):
    __tablename__ = "m365_subscriptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Graph subscription id
    subscription_id: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)

    mailbox: Mapped[str] = mapped_column(String(320), nullable=False)
    resource: Mapped[str] = mapped_column(String(400), nullable=False)  # e.g. users/{id}/messages
    change_type: Mapped[str] = mapped_column(String(80), nullable=False, default="created")

    notification_url: Mapped[str] = mapped_column(String(400), nullable=False)
    client_state: Mapped[str] = mapped_column(String(200), nullable=False)

    expiration_utc: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    status: Mapped[str] = mapped_column(String(30), nullable=False, default="ACTIVE")  # ACTIVE/DELETED/ERROR
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    __table_args__ = (
        Index("ix_m365_subs_mailbox", "mailbox"),
        Index("ix_m365_subs_status", "status"),
        Index("ix_m365_subs_exp", "expiration_utc"),
    )


class M365WebhookEvent(Base):
    __tablename__ = "m365_webhook_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    subscription_id: Mapped[str] = mapped_column(String(80), nullable=False)
    notification_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    resource: Mapped[str] = mapped_column(String(400), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_m365_webhook_event_key"),
        Index("ix_m365_webhook_event_subscription", "subscription_id"),
        Index("ix_m365_webhook_event_created", "created_at"),
    )


class M365Mailbox(Base):
    __tablename__ = "m365_mailboxes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    mailbox: Mapped[str] = mapped_column(String(320), nullable=False, unique=True)
    mode: Mapped[str] = mapped_column(String(10), nullable=False, default="OBSERVE")
    export_format: Mapped[str] = mapped_column(String(10), nullable=False, default="csv")
    move_emails_to_intent_folders: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    auto_reply_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    intents: Mapped[list["Intent"]] = relationship(
        back_populates="mailbox",
        cascade="all, delete-orphan",
    )

    __table_args__ = (Index("ix_m365_mailboxes_mailbox", "mailbox"),)


class M365MailboxIntentFieldConfig(Base):
    __tablename__ = "m365_mailbox_intent_fields"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    mailbox_id: Mapped[str] = mapped_column(ForeignKey("m365_mailboxes.id"), nullable=False)
    intent_id: Mapped[str] = mapped_column(ForeignKey("intents.id"), nullable=False)

    field_config: Mapped[list[dict]] = mapped_column(SQLITE_JSON, nullable=False, default=list)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("mailbox_id", "intent_id", name="uq_m365_mailbox_intent_fields"),
        Index("ix_m365_mailbox_intent_fields_mailbox", "mailbox_id"),
        Index("ix_m365_mailbox_intent_fields_intent", "intent_id"),
    )


class Intent(Base):
    __tablename__ = "intents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    mailbox_id: Mapped[str] = mapped_column(ForeignKey("m365_mailboxes.id"), nullable=False)
    mailbox: Mapped["M365Mailbox"] = relationship(back_populates="intents")

    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    examples: Mapped[list[str]] = mapped_column(SQLITE_JSON, nullable=False, default=list)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("mailbox_id", "name", name="uq_intents_mailbox_name"),
        Index("ix_intents_mailbox", "mailbox_id"),
        Index("ix_intents_name", "name"),
    )
