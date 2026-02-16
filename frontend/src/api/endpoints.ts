export const endpoints = {
  emails: {
    list: "/api/emails",
    detail: (id: string) => `/api/emails/${id}`,
    feedback: (id: string) => `/api/emails/${id}/feedback`,
    rerun: (id: string) => `/api/emails/${id}/rerun`,
  },
  intents: {
    list: "/api/intents",
    create: "/api/intents",
    update: (intentId: string) => `/api/intents/${intentId}`,
    delete: (intentId: string) => `/api/intents/${intentId}`,
    reassign: (intentId: string) => `/api/intents/${intentId}/reassign`,
  },
  settings: {
    get: "/api/settings",
    update: "/api/settings",
  },
  stats: {
    get: "/api/stats",
  },
  m365: {
    sync: "/api/integrations/m365/sync",
    subscriptions: {
      list: "/api/integrations/m365/subscriptions",
      create: "/api/integrations/m365/subscriptions",
      delete: (subscriptionId: string) => `/api/integrations/m365/subscriptions/${subscriptionId}`,
    },
    mailboxes: {
      list: "/api/integrations/m365/mailboxes",
      create: "/api/integrations/m365/mailboxes",
      delete: (mailboxId: string) => `/api/integrations/m365/mailboxes/${mailboxId}`,
      updateMode: (mailboxId: string) => `/api/integrations/m365/mailboxes/${mailboxId}/mode`,
      updateExportFormat: (mailboxId: string) =>
        `/api/integrations/m365/mailboxes/${mailboxId}/export-format`,
      updateMoveToIntentFolders: (mailboxId: string) =>
        `/api/integrations/m365/mailboxes/${mailboxId}/move-intent-folders`,
      updateAutoReply: (mailboxId: string) =>
        `/api/integrations/m365/mailboxes/${mailboxId}/auto-reply`,
      intentFields: (mailboxId: string, intentId: string) =>
        `/api/integrations/m365/mailboxes/${mailboxId}/intents/${intentId}/fields`,
    },
  },
} as const;
