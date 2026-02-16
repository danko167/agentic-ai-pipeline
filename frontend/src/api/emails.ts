import { api } from "../lib/api";
import { endpoints } from "./endpoints";
import type { EmailListResponse, EmailDetail } from "../lib/types";

export const emailsApi = {
  /**
   * List emails with optional limit
   */
  list: async (page = 1, pageSize = 50) => {
    const res = await api.get<EmailListResponse>(endpoints.emails.list, {
      params: { page, page_size: pageSize },
    });
    return res.data;
  },

  /**
   * Get email details by ID
   */
  getById: async (id: string) => {
    const res = await api.get<EmailDetail>(endpoints.emails.detail(id));
    return res.data;
  },

  /**
   * Submit feedback for an email's intent
   */
  submitFeedback: async (
    id: string,
    payload: { is_correct: boolean; correct_intent?: string; corrected_fields?: Record<string, unknown>; notes?: string }
  ) => {
    const res = await api.post<EmailDetail>(endpoints.emails.feedback(id), payload);
    return res.data;
  },

  /**
   * Re-run extraction for an email
   */
  rerunExtraction: async (id: string) => {
    const res = await api.post<EmailDetail>(endpoints.emails.rerun(id));
    return res.data;
  },
};
