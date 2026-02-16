import { api } from "../lib/api";
import { endpoints } from "./endpoints";
import type { SettingsItem } from "../lib/types";

export const settingsApi = {
  get: async () => {
    const res = await api.get<SettingsItem>(endpoints.settings.get);
    return res.data;
  },

  update: async (payload: Partial<SettingsItem>) => {
    const res = await api.put<SettingsItem>(endpoints.settings.update, payload);
    return res.data;
  },
};
