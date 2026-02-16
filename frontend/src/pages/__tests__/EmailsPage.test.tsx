import { screen, waitFor } from "@testing-library/react";
import { afterEach, describe, it, vi } from "vitest";
import { EmailsPage } from "../EmailsPage";
import { renderWithProviders } from "../../test/render";
import { emailsApi, intentsApi } from "../../api";
import type { EmailListResponse } from "../../lib/types";

vi.mock("../../api", () => ({
  emailsApi: {
    list: vi.fn(),
    getById: vi.fn(),
    submitFeedback: vi.fn(),
    rerunExtraction: vi.fn(),
  },
  intentsApi: {
    list: vi.fn(),
  },
}));

const mockedEmailsApi = vi.mocked(emailsApi);
const mockedIntentsApi = vi.mocked(intentsApi);

afterEach(() => {
  vi.clearAllMocks();
});

describe("EmailsPage", () => {
  it("shows empty state", async () => {
    mockedEmailsApi.list.mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 10,
    } satisfies EmailListResponse);
    mockedIntentsApi.list.mockResolvedValue([]);

    renderWithProviders(<EmailsPage />);

    expect(await screen.findByText("No emails yet.")).toBeInTheDocument();
    expect(mockedEmailsApi.list).toHaveBeenCalledWith(1, 10);
  });

  it("renders unconfirmed intent rows", async () => {
    mockedEmailsApi.list.mockResolvedValue({
      items: [
        {
          id: "email-1",
          mailbox: "ops@contoso.com",
          from_email: "user@contoso.com",
          subject: "Order status",
          status: "processed",
          received_at: "2024-01-01T00:00:00Z",
          extraction: {
            intent: "Order Status",
            confidence: 92,
            fields: {},
            prompt_tokens: 1,
            completion_tokens: 1,
            total_tokens: 2,
            config: null,
          },
          feedback: null,
        },
      ],
      total: 1,
      page: 1,
      page_size: 10,
    } satisfies EmailListResponse);
    mockedIntentsApi.list.mockResolvedValue([]);

    renderWithProviders(<EmailsPage />);

    expect(await screen.findByText("Order Status")).toBeInTheDocument();
    expect(screen.getByText("Unconfirmed")).toBeInTheDocument();
  });

  it("reloads on global refresh event", async () => {
    mockedEmailsApi.list.mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 10,
    } satisfies EmailListResponse);
    mockedIntentsApi.list.mockResolvedValue([]);

    renderWithProviders(<EmailsPage />);

    expect(await screen.findByText("No emails yet.")).toBeInTheDocument();
    expect(mockedEmailsApi.list).toHaveBeenCalledTimes(1);

    window.dispatchEvent(new Event("aap:global-refresh"));

    await waitFor(() => {
      expect(mockedEmailsApi.list).toHaveBeenCalledTimes(2);
      expect(mockedIntentsApi.list).toHaveBeenCalledTimes(2);
    });
  });
});
