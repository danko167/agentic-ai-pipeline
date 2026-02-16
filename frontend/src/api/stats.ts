import { api } from "../lib/api";
import { endpoints } from "./endpoints";
import type { StatsResponse } from "../lib/types";

export const statsApi = {
  get: async () => {
    const res = await api.get<StatsResponse>(endpoints.stats.get);
    return res.data;
  },
};
