from pydantic import BaseModel


class StatsOverview(BaseModel):
    mailboxes: int
    subscriptions: int
    emails: int
    total_tokens: int


class CountByMailbox(BaseModel):
    mailbox: str
    count: int


class CountByIntent(BaseModel):
    intent: str
    count: int


class MailboxIntentCount(BaseModel):
    mailbox: str
    intent: str
    count: int


class MailboxTokenStats(BaseModel):
    mailbox: str
    total_tokens: int
    avg_tokens: float


class StatsResponse(BaseModel):
    overview: StatsOverview
    emails_per_mailbox: list[CountByMailbox]
    emails_per_intent_confirmed: list[CountByIntent]
    emails_per_intent_observed: list[CountByIntent]
    intents_per_mailbox_confirmed: list[MailboxIntentCount]
    intents_per_mailbox_observed: list[MailboxIntentCount]
    tokens_per_mailbox: list[MailboxTokenStats]
