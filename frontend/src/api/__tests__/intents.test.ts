import { afterEach, describe, it, vi } from "vitest";
import { intentsApi } from "../intents";
import { api } from "../../lib/api";
import { endpoints } from "../endpoints";

vi.mock("../../lib/api", () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
  },
}));

const mockedApi = api as unknown as {
  get: ReturnType<typeof vi.fn>;
  post: ReturnType<typeof vi.fn>;
  patch: ReturnType<typeof vi.fn>;
  delete: ReturnType<typeof vi.fn>;
};

afterEach(() => {
  vi.clearAllMocks();
});

describe("intentsApi", () => {
  it("lists intents with mailbox filter", async () => {
    mockedApi.get.mockResolvedValue({ data: [] });

    await intentsApi.list("mailbox-1");

    expect(mockedApi.get).toHaveBeenCalledWith(endpoints.intents.list, {
      params: { mailbox_id: "mailbox-1" },
    });
  });

  it("creates an intent", async () => {
    mockedApi.post.mockResolvedValue({ data: { id: "intent-1" } });

    await intentsApi.create({
      mailbox_id: "mailbox-1",
      name: "Order Status",
      description: "Track orders",
      examples: ["order 1"],
    });

    expect(mockedApi.post).toHaveBeenCalledWith(endpoints.intents.create, {
      mailbox_id: "mailbox-1",
      name: "Order Status",
      description: "Track orders",
      examples: ["order 1"],
    });
  });

  it("updates an intent", async () => {
    mockedApi.patch.mockResolvedValue({ data: { id: "intent-1" } });

    await intentsApi.update("intent-1", { name: "Updated" });

    expect(mockedApi.patch).toHaveBeenCalledWith(
      endpoints.intents.update("intent-1"),
      { name: "Updated" }
    );
  });

  it("deletes an intent", async () => {
    mockedApi.delete.mockResolvedValue({ data: { deleted: "intent-1" } });

    await intentsApi.delete("intent-1");

    expect(mockedApi.delete).toHaveBeenCalledWith(endpoints.intents.delete("intent-1"));
  });

  it("reassigns emails", async () => {
    mockedApi.post.mockResolvedValue({ data: { updated: 1 } });

    await intentsApi.reassign("intent-1", "intent-2");

    expect(mockedApi.post).toHaveBeenCalledWith(
      endpoints.intents.reassign("intent-1"),
      { replacement_intent_id: "intent-2" }
    );
  });
});
