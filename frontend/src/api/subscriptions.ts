import { api } from "../lib/api";
import { endpoints } from "./endpoints";
import type {
  MailboxFieldConfig,
  M365Mailbox,
  M365MailboxIntentFieldConfig,
  M365Subscription,
} from "../lib/types";

type M365SyncResponse = {
  enqueued_total: number;
  per_mailbox: Record<string, number>;
};


export const subscriptionsApi = {
  syncInbox: async (lookback_hours?: number | null, mailbox_id?: string | null) => {
    const payload: Record<string, number | string> = {};
    if (lookback_hours) {
      payload.lookback_hours = lookback_hours;
    }
    if (mailbox_id) {
      payload.mailbox_id = mailbox_id;
    }
    const res = await api.post<M365SyncResponse>(endpoints.m365.sync, payload);
    return res.data;
  },
  subscriptions: {
    /**
     * List all M365 subscriptions
     */
    list: async () => {
      const res = await api.get<M365Subscription[]>(endpoints.m365.subscriptions.list);
      return res.data;
    },

    /**
     * Create a new M365 subscription
     */
    create: async (mailbox: string) => {
      const res = await api.post<M365Subscription>(endpoints.m365.subscriptions.create, { mailbox });
      return res.data;
    },

    /**
     * Delete an M365 subscription by ID
     */
    delete: async (subscriptionId: string) => {
      const res = await api.delete<{ deleted: string }>(
        endpoints.m365.subscriptions.delete(subscriptionId)
      );
      return res.data;
    },
  },
  mailboxes: {
    /**
     * List all stored mailboxes
     */
    list: async () => {
      const res = await api.get<M365Mailbox[]>(endpoints.m365.mailboxes.list);
      return res.data;
    },

    /**
     * Add a mailbox to the DB
     */
    create: async (mailbox: string) => {
      const res = await api.post<M365Mailbox>(endpoints.m365.mailboxes.create, { mailbox });
      return res.data;
    },

    /**
     * Delete a mailbox by ID
     */
    delete: async (mailboxId: string) => {
      const res = await api.delete<{ deleted: string }>(endpoints.m365.mailboxes.delete(mailboxId));
      return res.data;
    },

    /**
     * Update mailbox processing mode
     */
    updateMode: async (mailboxId: string, mode: "OBSERVE" | "ACTIVE") => {
      const res = await api.patch<M365Mailbox>(
        endpoints.m365.mailboxes.updateMode(mailboxId),
        { mode }
      );
      return res.data;
    },

    /**
     * Update mailbox export format
     */
    updateExportFormat: async (mailboxId: string, export_format: "csv" | "xlsx" | "json") => {
      const res = await api.patch<M365Mailbox>(
        endpoints.m365.mailboxes.updateExportFormat(mailboxId),
        { export_format }
      );
      return res.data;
    },

    /**
     * Update mailbox move-to-intent-folders setting
     */
    updateMoveToIntentFolders: async (mailboxId: string, move_emails_to_intent_folders: boolean) => {
      const res = await api.patch<M365Mailbox>(
        endpoints.m365.mailboxes.updateMoveToIntentFolders(mailboxId),
        { move_emails_to_intent_folders }
      );
      return res.data;
    },

    /**
     * Update mailbox auto-reply setting
     */
    updateAutoReply: async (mailboxId: string, auto_reply_enabled: boolean) => {
      const res = await api.patch<M365Mailbox>(
        endpoints.m365.mailboxes.updateAutoReply(mailboxId),
        { auto_reply_enabled }
      );
      return res.data;
    },

    /**
     * Get mailbox+intent field configuration
     */
    getIntentFields: async (mailboxId: string, intentId: string) => {
      const res = await api.get<M365MailboxIntentFieldConfig>(
        endpoints.m365.mailboxes.intentFields(mailboxId, intentId)
      );
      return res.data;
    },

    /**
     * Update mailbox+intent field configuration
     */
    updateIntentFields: async (
      mailboxId: string,
      intentId: string,
      field_config: MailboxFieldConfig[]
    ) => {
      const res = await api.patch<M365MailboxIntentFieldConfig>(
        endpoints.m365.mailboxes.intentFields(mailboxId, intentId),
        { field_config }
      );
      return res.data;
    },

  },
};
