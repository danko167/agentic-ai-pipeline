from fastapi import APIRouter, Depends
from sqlalchemy import select, func, and_
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db.models import EmailMessage, PipelineRun, LLMExtraction, M365Mailbox, Intent
from app.integrations.m365.subscriptions import list_subscriptions
from app.intent.parsing import _normalize_intent_name
from app.schemas.stats import (
    StatsResponse,
    StatsOverview,
    CountByMailbox,
    CountByIntent,
    MailboxIntentCount,
    MailboxTokenStats,
)

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("", response_model=StatsResponse)
def get_stats(db: Session = Depends(get_db)):
    mailboxes = db.execute(select(func.count()).select_from(M365Mailbox)).scalar_one()
    try:
        subscriptions = len(list_subscriptions())
    except Exception:
        subscriptions = 0
    emails = db.execute(select(func.count()).select_from(EmailMessage)).scalar_one()

    mailbox_label = func.coalesce(M365Mailbox.mailbox, EmailMessage.mailbox).label("mailbox")

    emails_per_mailbox_rows = db.execute(
        select(mailbox_label, func.count().label("count"))
        .select_from(EmailMessage)
        .outerjoin(M365Mailbox, M365Mailbox.id == EmailMessage.mailbox)
        .group_by(mailbox_label)
        .order_by(mailbox_label.asc())
    ).all()

    latest_run_subq = (
        select(
            PipelineRun.email_id.label("email_id"),
            func.max(PipelineRun.created_at).label("max_created"),
        )
        .group_by(PipelineRun.email_id)
        .subquery()
    )

    latest_runs = (
        select(
            PipelineRun.id.label("run_id"),
            PipelineRun.email_id.label("email_id"),
        )
        .join(
            latest_run_subq,
            and_(
                PipelineRun.email_id == latest_run_subq.c.email_id,
                PipelineRun.created_at == latest_run_subq.c.max_created,
            ),
        )
        .subquery()
    )

    intent_label = func.coalesce(LLMExtraction.intent, "unknown").label("intent")

    intents_per_mailbox_rows = db.execute(
        select(
            mailbox_label,
            intent_label,
            func.count().label("count"),
        )
        .select_from(EmailMessage)
        .outerjoin(M365Mailbox, M365Mailbox.id == EmailMessage.mailbox)
        .join(latest_runs, EmailMessage.id == latest_runs.c.email_id)
        .join(LLMExtraction, LLMExtraction.run_id == latest_runs.c.run_id)
        .group_by(mailbox_label, intent_label)
        .order_by(mailbox_label.asc(), intent_label.asc())
    ).all()

    emails_per_intent_rows = db.execute(
        select(
            intent_label,
            func.count().label("count"),
        )
        .select_from(latest_runs)
        .join(LLMExtraction, LLMExtraction.run_id == latest_runs.c.run_id)
        .group_by(intent_label)
        .order_by(intent_label.asc())
    ).all()

    intents = db.execute(select(Intent)).scalars().all()
    intent_map = {
        _normalize_intent_name(intent.name): intent.name
        for intent in intents
        if intent.name
    }

    def normalize_intent(raw: str | None) -> str:
        return _normalize_intent_name(raw or "")

    total_tokens = db.execute(
        select(func.coalesce(func.sum(LLMExtraction.total_tokens), 0))
        .select_from(latest_runs)
        .join(LLMExtraction, LLMExtraction.run_id == latest_runs.c.run_id)
    ).scalar_one()

    tokens_per_mailbox_rows = db.execute(
        select(
            mailbox_label,
            func.coalesce(func.sum(LLMExtraction.total_tokens), 0).label("total_tokens"),
            func.coalesce(func.avg(LLMExtraction.total_tokens), 0).label("avg_tokens"),
        )
        .select_from(EmailMessage)
        .outerjoin(M365Mailbox, M365Mailbox.id == EmailMessage.mailbox)
        .join(latest_runs, EmailMessage.id == latest_runs.c.email_id)
        .join(LLMExtraction, LLMExtraction.run_id == latest_runs.c.run_id)
        .group_by(mailbox_label)
        .order_by(mailbox_label.asc())
    ).all()

    overview = StatsOverview(
        mailboxes=mailboxes,
        subscriptions=subscriptions,
        emails=emails,
        total_tokens=total_tokens,
    )

    emails_per_intent_confirmed: dict[str, int] = {}
    emails_per_intent_observed: dict[str, int] = {}
    for intent, count in emails_per_intent_rows:
        norm = normalize_intent(intent)
        if not norm:
            continue
        if norm in intent_map:
            emails_per_intent_confirmed[norm] = emails_per_intent_confirmed.get(norm, 0) + int(count or 0)
        else:
            emails_per_intent_observed[norm] = emails_per_intent_observed.get(norm, 0) + int(count or 0)

    intents_per_mailbox_confirmed: dict[tuple[str, str], int] = {}
    intents_per_mailbox_observed: dict[tuple[str, str], int] = {}
    for mailbox, intent, count in intents_per_mailbox_rows:
        norm = normalize_intent(intent)
        if not norm:
            continue
        key = (str(mailbox), norm)
        if norm in intent_map:
            intents_per_mailbox_confirmed[key] = intents_per_mailbox_confirmed.get(key, 0) + int(count or 0)
        else:
            intents_per_mailbox_observed[key] = intents_per_mailbox_observed.get(key, 0) + int(count or 0)

    return StatsResponse(
        overview=overview,
        emails_per_mailbox=[
            CountByMailbox(mailbox=row[0], count=row[1]) for row in emails_per_mailbox_rows
        ],
        emails_per_intent_confirmed=[
            CountByIntent(intent=intent_map[norm], count=value)
            for norm, value in sorted(emails_per_intent_confirmed.items())
        ],
        emails_per_intent_observed=[
            CountByIntent(intent=norm, count=value)
            for norm, value in sorted(emails_per_intent_observed.items())
        ],
        intents_per_mailbox_confirmed=[
            MailboxIntentCount(mailbox=mailbox, intent=intent_map[norm], count=count)
            for (mailbox, norm), count in sorted(intents_per_mailbox_confirmed.items())
        ],
        intents_per_mailbox_observed=[
            MailboxIntentCount(mailbox=mailbox, intent=norm, count=count)
            for (mailbox, norm), count in sorted(intents_per_mailbox_observed.items())
        ],
        tokens_per_mailbox=[
            MailboxTokenStats(
                mailbox=row[0],
                total_tokens=int(row[1] or 0),
                avg_tokens=float(row[2] or 0),
            )
            for row in tokens_per_mailbox_rows
        ],
    )
