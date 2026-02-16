import { screen } from "@testing-library/react";
import { afterEach, describe, it, vi } from "vitest";
import { SubscriptionsPage } from "../SubscriptionsPage";
import { renderWithProviders } from "../../test/render";
import { subscriptionsApi } from "../../api";
import type { M365Mailbox, M365Subscription } from "../../lib/types";

vi.mock("../../api", () => ({
  subscriptionsApi: {
    subscriptions: {
      list: vi.fn(),
      create: vi.fn(),
      delete: vi.fn(),
    },
    mailboxes: {
      list: vi.fn(),
      create: vi.fn(),
      delete: vi.fn(),
      updateMode: vi.fn(),
    },
  },
}));

const mockedSubscriptionsApi = vi.mocked(subscriptionsApi);

afterEach(() => {
  vi.clearAllMocks();
});

describe("SubscriptionsPage", () => {
  it("renders mailbox and ingestion counts", async () => {
    mockedSubscriptionsApi.subscriptions.list.mockResolvedValue([
      {
        subscription_id: "sub-1",
        mailbox: "ops@contoso.com",
        resource: "/users/ops@contoso.com/messages",
        change_type: "created",
        notification_url: "https://example.test",
        expiration_utc: "2024-01-01T00:00:00Z",
        client_state: "state",
      },
    ] satisfies M365Subscription[]);

    mockedSubscriptionsApi.mailboxes.list.mockResolvedValue([
      {
        id: "mailbox-1",
        mailbox: "ops@contoso.com",
        mode: "ACTIVE",
        created_at: "2024-01-01T00:00:00Z",
        export_format: "csv",
        move_emails_to_intent_folders: true,
        auto_reply_enabled: true,
      },
      {
        id: "mailbox-2",
        mailbox: "support@contoso.com",
        mode: "OBSERVE",
        created_at: "2024-01-01T00:00:00Z",
        export_format: "csv",
        move_emails_to_intent_folders: false,
        auto_reply_enabled: false,
      },
    ] satisfies M365Mailbox[]);

    renderWithProviders(<SubscriptionsPage />);

    expect(await screen.findByText("Mailboxes & ingestion")).toBeInTheDocument();
    expect(screen.getByText("2 mailboxes")).toBeInTheDocument();
    expect(screen.getByText("1 ingesting")).toBeInTheDocument();
  });
});
