import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, it, vi } from "vitest";
import { SettingsPage } from "../SettingsPage";
import { renderWithProviders } from "../../test/render";
import { settingsApi, subscriptionsApi } from "../../api";
import type { M365Mailbox, SettingsItem } from "../../lib/types";

vi.mock("../../api", () => ({
  settingsApi: {
    get: vi.fn(),
    update: vi.fn(),
  },
  subscriptionsApi: {
    mailboxes: {
      list: vi.fn(),
      updateExportFormat: vi.fn(),
      updateMoveToIntentFolders: vi.fn(),
      updateAutoReply: vi.fn(),
    },
    syncInbox: vi.fn(),
  },
}));

const mockedSettingsApi = vi.mocked(settingsApi);
const mockedSubscriptionsApi = vi.mocked(subscriptionsApi);

afterEach(() => {
  vi.clearAllMocks();
});

describe("SettingsPage", () => {
  it("renders settings values and export format", async () => {
    mockedSettingsApi.get.mockResolvedValue({
      storage_location: "C:\\data\\emails",
      m365_sync_lookback_hours: 12,
    } satisfies SettingsItem);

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
    ] satisfies M365Mailbox[]);

    renderWithProviders(<SettingsPage />);

    expect(await screen.findByDisplayValue("C:\\data\\emails")).toBeInTheDocument();

    const savedBadges = await screen.findAllByText("Saved");
    expect(savedBadges.length).toBeGreaterThan(0);

    expect(await screen.findByText("Current format: CSV")).toBeInTheDocument();
  });

  it("saves intent folder and auto-reply toggles", async () => {
    mockedSettingsApi.get.mockResolvedValue({
      storage_location: "C:\\data\\emails",
      m365_sync_lookback_hours: 12,
    } satisfies SettingsItem);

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
    ] satisfies M365Mailbox[]);

    mockedSubscriptionsApi.mailboxes.updateMoveToIntentFolders.mockResolvedValue({
      id: "mailbox-1",
      mailbox: "ops@contoso.com",
      mode: "ACTIVE",
      created_at: "2024-01-01T00:00:00Z",
      export_format: "csv",
      move_emails_to_intent_folders: false,
      auto_reply_enabled: true,
    } satisfies M365Mailbox);

    mockedSubscriptionsApi.mailboxes.updateAutoReply.mockResolvedValue({
      id: "mailbox-1",
      mailbox: "ops@contoso.com",
      mode: "ACTIVE",
      created_at: "2024-01-01T00:00:00Z",
      export_format: "csv",
      move_emails_to_intent_folders: false,
      auto_reply_enabled: false,
    } satisfies M365Mailbox);

    renderWithProviders(<SettingsPage />);

    const [moveSwitch, autoSwitch] = await screen.findAllByRole("switch");

    fireEvent.click(moveSwitch);
    fireEvent.click(autoSwitch);

    const saveButtons = screen.getAllByRole("button", { name: "Save" });
    fireEvent.click(saveButtons[2]);
    fireEvent.click(saveButtons[3]);

    await waitFor(() => {
      expect(mockedSubscriptionsApi.mailboxes.updateMoveToIntentFolders).toHaveBeenCalledWith(
        "mailbox-1",
        false
      );
      expect(mockedSubscriptionsApi.mailboxes.updateAutoReply).toHaveBeenCalledWith(
        "mailbox-1",
        false
      );
    });

  });
});
