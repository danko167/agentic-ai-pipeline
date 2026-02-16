import { screen } from "@testing-library/react";
import { afterEach, describe, it, vi } from "vitest";
import { FieldConfigModal } from "../FieldConfigModal";
import { renderWithProviders } from "../../../test/render";
import { subscriptionsApi } from "../../../api";
import type { IntentItem } from "../../../lib/types";

vi.mock("../../../api", () => ({
  subscriptionsApi: {
    mailboxes: {
      getIntentFields: vi.fn(),
      updateIntentFields: vi.fn(),
    },
  },
}));

const mockedSubscriptionsApi = vi.mocked(subscriptionsApi);

if (!globalThis.crypto || !("randomUUID" in globalThis.crypto)) {
  Object.defineProperty(globalThis, "crypto", {
    value: {
      randomUUID: () => "test-uuid",
    },
  });
}

afterEach(() => {
  vi.clearAllMocks();
});

describe("FieldConfigModal", () => {
  it("shows empty state when intent is missing", () => {
    renderWithProviders(
      <FieldConfigModal opened onClose={() => { }} intent={null} />
    );

    expect(screen.getByText("No intent selected.")).toBeInTheDocument();
  });

  it("loads and renders intent fields", async () => {
    const intent: IntentItem = {
      id: "intent-1",
      mailbox_id: "mailbox-1",
      mailbox: "ops@contoso.com",
      name: "Order Status",
      description: "Track orders",
      examples: [],
      field_count: 1,
      field_names: ["order_id"],
      created_at: "2024-01-01T00:00:00Z",
      updated_at: "2024-01-01T00:00:00Z",
    };

    mockedSubscriptionsApi.mailboxes.getIntentFields.mockResolvedValue({
      id: "config-1",
      mailbox_id: "mailbox-1",
      intent_id: "intent-1",
      field_config: [
        {
          name: "order_id",
          type: "string",
          description: "Order id",
          required: true,
          status: "confirmed",
        },
      ],
      created_at: "2024-01-01T00:00:00Z",
      updated_at: "2024-01-01T00:00:00Z",
    });

    renderWithProviders(
      <FieldConfigModal opened onClose={() => { }} intent={intent} />
    );

    expect(await screen.findByDisplayValue("order_id")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();
  });
});
