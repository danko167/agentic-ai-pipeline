import { afterEach, describe, it, vi } from "vitest";
import { statsApi } from "../stats";
import { api } from "../../lib/api";
import { endpoints } from "../endpoints";

vi.mock("../../lib/api", () => ({
  api: {
    get: vi.fn(),
  },
}));

const mockedApi = api as unknown as {
  get: ReturnType<typeof vi.fn>;
};

afterEach(() => {
  vi.clearAllMocks();
});

describe("statsApi", () => {
  it("gets stats", async () => {
    mockedApi.get.mockResolvedValue({ data: { overview: null } });

    await statsApi.get();

    expect(mockedApi.get).toHaveBeenCalledWith(endpoints.stats.get);
  });
});
