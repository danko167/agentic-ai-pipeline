import { afterEach, describe, it, vi } from "vitest";
import { subscriptionsApi } from "../subscriptions";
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

describe("subscriptionsApi", () => {
  it("syncs inbox with payload", async () => {
    mockedApi.post.mockResolvedValue({ data: { enqueued_total: 1, per_mailbox: {} } });

    await subscriptionsApi.syncInbox(12, "mailbox-1");

    expect(mockedApi.post).toHaveBeenCalledWith(endpoints.m365.sync, {
      lookback_hours: 12,
      mailbox_id: "mailbox-1",
    });
  });

  it("lists subscriptions", async () => {
    mockedApi.get.mockResolvedValue({ data: [] });

    await subscriptionsApi.subscriptions.list();

    expect(mockedApi.get).toHaveBeenCalledWith(endpoints.m365.subscriptions.list);
  });

  it("updates mailbox mode", async () => {
    mockedApi.patch.mockResolvedValue({ data: { id: "mailbox-1" } });

    await subscriptionsApi.mailboxes.updateMode("mailbox-1", "ACTIVE");

    expect(mockedApi.patch).toHaveBeenCalledWith(
      endpoints.m365.mailboxes.updateMode("mailbox-1"),
      { mode: "ACTIVE" }
    );
  });

  it("updates export format", async () => {
    mockedApi.patch.mockResolvedValue({ data: { id: "mailbox-1" } });

    await subscriptionsApi.mailboxes.updateExportFormat("mailbox-1", "json");

    expect(mockedApi.patch).toHaveBeenCalledWith(
      endpoints.m365.mailboxes.updateExportFormat("mailbox-1"),
      { export_format: "json" }
    );
  });

  it("updates move-to-intent-folders", async () => {
    mockedApi.patch.mockResolvedValue({ data: { id: "mailbox-1" } });

    await subscriptionsApi.mailboxes.updateMoveToIntentFolders("mailbox-1", false);

    expect(mockedApi.patch).toHaveBeenCalledWith(
      endpoints.m365.mailboxes.updateMoveToIntentFolders("mailbox-1"),
      { move_emails_to_intent_folders: false }
    );
  });

  it("updates auto-reply", async () => {
    mockedApi.patch.mockResolvedValue({ data: { id: "mailbox-1" } });

    await subscriptionsApi.mailboxes.updateAutoReply("mailbox-1", true);

    expect(mockedApi.patch).toHaveBeenCalledWith(
      endpoints.m365.mailboxes.updateAutoReply("mailbox-1"),
      { auto_reply_enabled: true }
    );
  });

  it("loads intent fields", async () => {
    mockedApi.get.mockResolvedValue({ data: { id: "config-1" } });

    await subscriptionsApi.mailboxes.getIntentFields("mailbox-1", "intent-1");

    expect(mockedApi.get).toHaveBeenCalledWith(
      endpoints.m365.mailboxes.intentFields("mailbox-1", "intent-1")
    );
  });
});
