import { screen } from "@testing-library/react";
import { afterEach, describe, it, vi } from "vitest";
import { ViewEmailModal } from "../ViewEmailModal";
import { renderWithProviders } from "../../../test/render";
import { emailsApi, intentsApi } from "../../../api";
import type { EmailDetail } from "../../../lib/types";

vi.mock("../../../api", () => ({
  emailsApi: {
    submitFeedback: vi.fn(),
    getById: vi.fn(),
    rerunExtraction: vi.fn(),
  },
  intentsApi: {
    list: vi.fn(),
  },
}));

const mockedIntentsApi = vi.mocked(intentsApi);

afterEach(() => {
  vi.clearAllMocks();
});

describe("ViewEmailModal", () => {
  it("renders extraction summary and enables review", async () => {
    const onEmailUpdated = vi.fn();
    const email: EmailDetail = {
      id: "email-1",
      mailbox: "ops@contoso.com",
      from_email: "user@contoso.com",
      subject: "Order status",
      body_raw: "Body",
      body_normalized: "Body",
      status: "processed",
      created_at: "2024-01-01T00:00:00Z",
      extraction: {
        intent: "Order Status",
        confidence: 92,
        fields: {},
        prompt_tokens: 1,
        completion_tokens: 1,
        total_tokens: 2,
        config: {
          source: "intent",
          field_count: 0,
          field_names: [],
          intent_id: "intent-1",
          mailbox_id: "mailbox-1",
        },
      },
      feedback: null,
    };

    mockedIntentsApi.list.mockResolvedValue([]);

    renderWithProviders(
      <ViewEmailModal
        opened
        onClose={() => { }}
        onEmailUpdated={onEmailUpdated}
        email={email}
        loading={false}
      />
    );

    expect(await screen.findByText("Order status")).toBeInTheDocument();
    expect(screen.getByText("Predicted intent")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Mark correct" })).toBeEnabled();
  });
});
