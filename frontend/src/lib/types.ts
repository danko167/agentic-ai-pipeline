export type ExtractionSummary = {
  intent: string;
  confidence: number;
  fields: Record<string, unknown>;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  config?: ExtractionConfigSummary | null;
};

export type ExtractionConfigSummary = {
  source: "intent" | "mailbox" | "none";
  field_count: number;
  field_names: string[];
  intent_id?: string | null;
  mailbox_id?: string | null;
};

export type FeedbackSummary = {
  is_correct: boolean;
  predicted_intent: string;
  correct_intent: string;
  created_at: string;
};

export type EmailListItem = {
  id: string;
  mailbox: string;
  from_email: string;
  subject: string;
  status: string;
  received_at?: string | null;
  extraction?: ExtractionSummary | null;
  feedback?: FeedbackSummary | null;
};

export type EmailListResponse = {
  items: EmailListItem[];
  total: number;
  page: number;
  page_size: number;
};

export type EmailDetail = {
  id: string;
  mailbox: string;
  from_email: string;
  subject: string;
  body_raw: string;
  body_normalized: string;
  status: string;
  created_at: string;
  extraction?: ExtractionSummary | null;
  feedback?: FeedbackSummary | null;
};

export type IntentItem = {
  id: string;
  mailbox_id: string;
  mailbox: string; // mailbox address (display)
  name: string;
  description: string;
  examples: string[];
  field_count: number;
  field_names: string[];
  created_at: string;
  updated_at: string;
};


export type FeedbackItem = {
  id: string;
  email_id: string;
  predicted_intent: string;
  correct_intent: string;
  is_correct: boolean;
  corrected_fields: Record<string, unknown>;
  notes?: string | null;
  created_at: string;
};

export type MailboxFieldConfig = {
  name: string;
  type?: string;
  description?: string;
  required?: boolean;
  pattern?: string;
  hint?: string;
  examples?: string[];
  status?: "confirmed" | "suggested";
};

export type M365Subscription = {
  subscription_id: string;
  mailbox?: string | null;
  resource: string;
  change_type: string;
  notification_url: string;
  expiration_utc: string;
  client_state?: string | null;
};

export type M365Mailbox = {
  id: string;
  mailbox: string;
  mode: "OBSERVE" | "ACTIVE";
  created_at: string;
  export_format: "csv" | "xlsx" | "json";
  move_emails_to_intent_folders: boolean;
  auto_reply_enabled: boolean;
};

export type M365MailboxIntentFieldConfig = {
  id: string;
  mailbox_id: string;
  intent_id: string;
  field_config: MailboxFieldConfig[];
  created_at: string;
  updated_at: string;
};

export type SettingsItem = {
  storage_location: string | null;
  m365_sync_lookback_hours?: number | null;
};

export type StatsOverview = {
  mailboxes: number;
  subscriptions: number;
  emails: number;
  total_tokens: number;
};

export type CountByMailbox = {
  mailbox: string;
  count: number;
};

export type CountByIntent = {
  intent: string;
  count: number;
};

export type MailboxIntentCount = {
  mailbox: string;
  intent: string;
  count: number;
};

export type MailboxTokenStats = {
  mailbox: string;
  total_tokens: number;
  avg_tokens: number;
};

export type StatsResponse = {
  overview: StatsOverview;
  emails_per_mailbox: CountByMailbox[];
  emails_per_intent_confirmed: CountByIntent[];
  emails_per_intent_observed: CountByIntent[];
  intents_per_mailbox_confirmed: MailboxIntentCount[];
  intents_per_mailbox_observed: MailboxIntentCount[];
  tokens_per_mailbox: MailboxTokenStats[];
};
