import { afterEach, describe, it, vi } from "vitest";
import { settingsApi } from "../settings";
import { api } from "../../lib/api";
import { endpoints } from "../endpoints";

vi.mock("../../lib/api", () => ({
  api: {
    get: vi.fn(),
    put: vi.fn(),
  },
}));

const mockedApi = api as unknown as {
  get: ReturnType<typeof vi.fn>;
  put: ReturnType<typeof vi.fn>;
};

afterEach(() => {
  vi.clearAllMocks();
});

describe("settingsApi", () => {
  it("gets settings", async () => {
    mockedApi.get.mockResolvedValue({ data: { storage_location: null } });

    await settingsApi.get();

    expect(mockedApi.get).toHaveBeenCalledWith(endpoints.settings.get);
  });

  it("updates settings", async () => {
    mockedApi.put.mockResolvedValue({ data: { storage_location: "C:\\data" } });

    await settingsApi.update({ storage_location: "C:\\data" });

    expect(mockedApi.put).toHaveBeenCalledWith(endpoints.settings.update, {
      storage_location: "C:\\data",
    });
  });
});
