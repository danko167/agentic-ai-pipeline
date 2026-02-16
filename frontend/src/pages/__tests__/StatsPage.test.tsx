import { fireEvent, screen } from "@testing-library/react";
import { afterEach, describe, it, vi } from "vitest";
import { StatsPage } from "../StatsPage";
import { renderWithProviders } from "../../test/render";
import { statsApi } from "../../api";
import type { StatsResponse } from "../../lib/types";

vi.mock("../../api", () => ({
  statsApi: {
    get: vi.fn(),
  },
}));

const mockedStatsApi = vi.mocked(statsApi);

afterEach(() => {
  vi.clearAllMocks();
});

describe("StatsPage", () => {
  it("renders overview and mailbox totals", async () => {
    mockedStatsApi.get.mockResolvedValue({
      overview: {
        mailboxes: 2,
        subscriptions: 1,
        emails: 10,
        total_tokens: 250,
      },
      emails_per_mailbox: [{ mailbox: "ops@contoso.com", count: 10 }],
      emails_per_intent_confirmed: [],
      emails_per_intent_observed: [],
      intents_per_mailbox_confirmed: [
        { mailbox: "ops@contoso.com", intent: "Order Status", count: 3 },
      ],
      intents_per_mailbox_observed: [],
      tokens_per_mailbox: [
        { mailbox: "ops@contoso.com", total_tokens: 250, avg_tokens: 25 },
      ],
    } satisfies StatsResponse);

    renderWithProviders(<StatsPage />);

    expect(await screen.findByText("Mailbox totals")).toBeInTheDocument();
    expect(screen.getByText("ops@contoso.com")).toBeInTheDocument();

    const expandButton = screen.getByRole("button", {
      name: "Expand mailbox breakdown",
    });
    fireEvent.click(expandButton);

    expect(await screen.findByText("ops@contoso.com: 3")).toBeInTheDocument();
  });
});
