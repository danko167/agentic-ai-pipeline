import { describe, it, vi } from "vitest";
import axios from "axios";
import { api } from "../api";

vi.mock("axios", () => ({
  default: {
    create: vi.fn(() => ({ get: vi.fn() })),
  },
}));

describe("api client", () => {
  it("creates axios instance with timeout", () => {
    expect(axios.create).toHaveBeenCalledWith(
      expect.objectContaining({ timeout: 15000 })
    );
    expect(api).toBeDefined();
  });
});
