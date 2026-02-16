import { afterEach, describe, it, vi } from "vitest";
import { emailsApi } from "../emails";
import { api } from "../../lib/api";
import { endpoints } from "../endpoints";

vi.mock("../../lib/api", () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
  },
}));

const mockedApi = api as unknown as {
  get: ReturnType<typeof vi.fn>;
  post: ReturnType<typeof vi.fn>;
};

afterEach(() => {
  vi.clearAllMocks();
});

describe("emailsApi", () => {
  it("lists with pagination params", async () => {
    mockedApi.get.mockResolvedValue({
      data: { items: [], total: 0, page: 2, page_size: 25 },
    });

    await emailsApi.list(2, 25);

    expect(mockedApi.get).toHaveBeenCalledWith(endpoints.emails.list, {
      params: { page: 2, page_size: 25 },
    });
  });

  it("gets email by id", async () => {
    mockedApi.get.mockResolvedValue({ data: { id: "email-1" } });

    await emailsApi.getById("email-1");

    expect(mockedApi.get).toHaveBeenCalledWith(endpoints.emails.detail("email-1"));
  });

  it("submits feedback", async () => {
    mockedApi.post.mockResolvedValue({ data: { id: "email-1" } });

    await emailsApi.submitFeedback("email-1", {
      is_correct: true,
      correct_intent: "Order Status",
    });

    expect(mockedApi.post).toHaveBeenCalledWith(
      endpoints.emails.feedback("email-1"),
      {
        is_correct: true,
        correct_intent: "Order Status",
      }
    );
  });

  it("reruns extraction", async () => {
    mockedApi.post.mockResolvedValue({ data: { id: "email-1" } });

    await emailsApi.rerunExtraction("email-1");

    expect(mockedApi.post).toHaveBeenCalledWith(endpoints.emails.rerun("email-1"));
  });
});
