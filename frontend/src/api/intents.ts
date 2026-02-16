import { api } from "../lib/api";
import { endpoints } from "./endpoints";
import type { IntentItem } from "../lib/types";

export const intentsApi = {
  list: async (mailboxId?: string) => {
    const res = await api.get<IntentItem[]>(
      endpoints.intents.list,
      mailboxId ? { params: { mailbox_id: mailboxId } } : undefined
    );
    return res.data;
  },

  create: async (payload: {
    mailbox_id: string;
    name: string;
    description?: string;
    examples?: string[];
  }) => {
    const res = await api.post<IntentItem>(endpoints.intents.create, payload);
    return res.data;
  },

  update: async (
    intentId: string,
    payload: { name?: string; description?: string; examples?: string[] }
  ) => {
    const res = await api.patch<IntentItem>(endpoints.intents.update(intentId), payload);
    return res.data;
  },

  delete: async (intentId: string) => {
    const res = await api.delete<{ deleted: string }>(endpoints.intents.delete(intentId));
    return res.data;
  },

  reassign: async (intentId: string, replacementIntentId: string) => {
    const res = await api.post<{ updated: number }>(
      endpoints.intents.reassign(intentId),
      { replacement_intent_id: replacementIntentId }
    );
    return res.data;
  },
};
