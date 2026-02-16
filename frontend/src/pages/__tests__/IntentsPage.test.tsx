import { screen } from "@testing-library/react";
import { afterEach, describe, it, vi } from "vitest";
import { IntentsPage } from "../IntentsPage";
import { renderWithProviders } from "../../test/render";
import { intentsApi, subscriptionsApi } from "../../api";
import type { IntentItem, M365Mailbox } from "../../lib/types";

vi.mock("../../api", () => ({
  intentsApi: {
    list: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    delete: vi.fn(),
    reassign: vi.fn(),
  },
  subscriptionsApi: {
    mailboxes: {
      list: vi.fn(),
    },
  },
}));

const mockedIntentsApi = vi.mocked(intentsApi);
const mockedSubscriptionsApi = vi.mocked(subscriptionsApi);

afterEach(() => {
  vi.clearAllMocks();
});

describe("IntentsPage", () => {
  it("shows empty state badge", async () => {
    mockedIntentsApi.list.mockResolvedValue([]);
    mockedSubscriptionsApi.mailboxes.list.mockResolvedValue([]);

    renderWithProviders(<IntentsPage />);

    expect(await screen.findByText("No intents")).toBeInTheDocument();
    expect(screen.getByText("Create intent")).toBeInTheDocument();
  });

  it("renders intent rows", async () => {
    mockedIntentsApi.list.mockResolvedValue([
      {
        id: "intent-1",
        mailbox_id: "mailbox-1",
        mailbox: "ops@contoso.com",
        name: "Order Status",
        description: "Track orders",
        examples: ["order 1"],
        field_count: 2,
        field_names: ["order_id", "status"],
        created_at: "2024-01-01T00:00:00Z",
        updated_at: "2024-01-01T00:00:00Z",
      },
    ] satisfies IntentItem[]);
    mockedSubscriptionsApi.mailboxes.list.mockResolvedValue([
      {
        id: "mailbox-1",
        mailbox: "ops@contoso.com",
        mode: "ACTIVE",
        created_at: "2024-01-01T00:00:00Z",
        export_format: "csv",
      },
    ] satisfies M365Mailbox[]);

    renderWithProviders(<IntentsPage />);

    expect(await screen.findByText("Order Status")).toBeInTheDocument();
    expect(screen.getByText("Track orders")).toBeInTheDocument();
  });
});
