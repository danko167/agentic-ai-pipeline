import { useCallback, useEffect, useState } from "react";
import {
  Badge,
  Button,
  Grid,
  Group,
  Loader,
  NumberInput,
  Paper,
  Select,
  Stack,
  Switch,
  Text,
  TextInput,
} from "@mantine/core";
import { IconDatabase, IconDeviceFloppy, IconRefresh } from "@tabler/icons-react";
import { settingsApi, subscriptionsApi } from "../api";
import type { M365Mailbox, SettingsItem } from "../lib/types";
import { PageHeader } from "../components/PageHeader";
import { GLOBAL_REFRESH_EVENT } from "../App";

export function SettingsPage() {
  const [loadingSettings, setLoadingSettings] = useState(false);
  const [savingSettings, setSavingSettings] = useState(false);
  const [savingLookback, setSavingLookback] = useState(false);
  const [syncingInbox, setSyncingInbox] = useState(false);
  const [settings, setSettings] = useState<SettingsItem | null>(null);
  const [storageInput, setStorageInput] = useState("");
  const [syncLookbackInput, setSyncLookbackInput] = useState<number | string>(24);
  const [mailboxItems, setMailboxItems] = useState<M365Mailbox[]>([]);
  const [mailboxes, setMailboxes] = useState<{ value: string; label: string }[]>([]);
  const [selectedMailbox, setSelectedMailbox] = useState<string | null>(null);
  const [syncSummary, setSyncSummary] = useState<string | null>(null);
  const [exportMailboxId, setExportMailboxId] = useState<string | null>(null);
  const [exportFormat, setExportFormat] = useState<"csv" | "xlsx" | "json">("csv");
  const [savingExportFormat, setSavingExportFormat] = useState(false);
  const [moveMailboxId, setMoveMailboxId] = useState<string | null>(null);
  const [moveToIntentFolders, setMoveToIntentFolders] = useState(true);
  const [savingMoveSetting, setSavingMoveSetting] = useState(false);
  const [replyMailboxId, setReplyMailboxId] = useState<string | null>(null);
  const [autoReplyEnabled, setAutoReplyEnabled] = useState(true);
  const [savingAutoReply, setSavingAutoReply] = useState(false);

  const loadSettings = useCallback(async () => {
    setLoadingSettings(true);
    try {
      const data = await settingsApi.get();
      setSettings(data);
      setStorageInput(data.storage_location ?? "");
      setSyncLookbackInput(data.m365_sync_lookback_hours ?? 24);
    } finally {
      setLoadingSettings(false);
    }
  }, []);

  useEffect(() => {
    void loadSettings();
  }, [loadSettings]);

  const loadMailboxes = useCallback(async () => {
    try {
      const data = await subscriptionsApi.mailboxes.list();
      setMailboxItems(data);
      setMailboxes(data.map((item) => ({ value: item.id, label: item.mailbox })));
      setExportMailboxId((prev) => {
        if (prev || data.length === 0) return prev;
        setExportFormat(data[0].export_format);
        return data[0].id;
      });
      setMoveMailboxId((prev) => {
        if (prev || data.length === 0) return prev;
        setMoveToIntentFolders(data[0].move_emails_to_intent_folders);
        return data[0].id;
      });
      setReplyMailboxId((prev) => {
        if (prev || data.length === 0) return prev;
        setAutoReplyEnabled(data[0].auto_reply_enabled);
        return data[0].id;
      });
    } catch {
      setMailboxItems([]);
      setMailboxes([]);
    }
  }, []);

  useEffect(() => {
    void loadMailboxes();
  }, [loadMailboxes]);

  useEffect(() => {
    if (!exportMailboxId) return;
    const selected = mailboxItems.find((item) => item.id === exportMailboxId);
    if (selected) {
      setExportFormat(selected.export_format);
    }
  }, [exportMailboxId, mailboxItems]);

  useEffect(() => {
    if (!moveMailboxId) return;
    const selected = mailboxItems.find((item) => item.id === moveMailboxId);
    if (selected) {
      setMoveToIntentFolders(selected.move_emails_to_intent_folders);
    }
  }, [moveMailboxId, mailboxItems]);

  useEffect(() => {
    if (!replyMailboxId) return;
    const selected = mailboxItems.find((item) => item.id === replyMailboxId);
    if (selected) {
      setAutoReplyEnabled(selected.auto_reply_enabled);
    }
  }, [replyMailboxId, mailboxItems]);

  useEffect(() => {
    const handler = () => void loadSettings();
    window.addEventListener(GLOBAL_REFRESH_EVENT, handler);
    return () => window.removeEventListener(GLOBAL_REFRESH_EVENT, handler);
  }, [loadSettings]);

  const saveSettings = async () => {
    setSavingSettings(true);
    try {
      const payload: SettingsItem = { storage_location: storageInput.trim() || null };
      const data = await settingsApi.update(payload);
      setSettings(data);
      setStorageInput(data.storage_location ?? "");
    } finally {
      setSavingSettings(false);
    }
  };

  const saveLookback = async () => {
    setSavingLookback(true);
    try {
      const lookback = typeof syncLookbackInput === "number" ? syncLookbackInput : null;
      const data = await settingsApi.update({ m365_sync_lookback_hours: lookback });
      setSettings(data);
      setSyncLookbackInput(data.m365_sync_lookback_hours ?? 24);
    } finally {
      setSavingLookback(false);
    }
  };

  const syncInboxNow = async () => {
    setSyncingInbox(true);
    setSyncSummary(null);
    try {
      const lookback = typeof syncLookbackInput === "number" ? syncLookbackInput : undefined;
      const result = await subscriptionsApi.syncInbox(lookback, selectedMailbox);
      const mailboxLabel = mailboxes.find((item) => item.value === selectedMailbox)?.label;
      const suffix = mailboxLabel ? ` for ${mailboxLabel}` : "";
      setSyncSummary(`Enqueued ${result.enqueued_total} email(s)${suffix}.`);
    } finally {
      setSyncingInbox(false);
    }
  };

  const selectedExportMailbox = mailboxItems.find((item) => item.id === exportMailboxId) || null;
  const exportIsDirty = selectedExportMailbox
    ? exportFormat !== selectedExportMailbox.export_format
    : false;

  const saveExportFormat = async () => {
    if (!exportMailboxId) return;

    setSavingExportFormat(true);
    try {
      const updated = await subscriptionsApi.mailboxes.updateExportFormat(
        exportMailboxId,
        exportFormat
      );
      setMailboxItems((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
      setExportFormat(updated.export_format);
    } finally {
      setSavingExportFormat(false);
    }
  };

  const saveMoveSetting = async () => {
    if (!moveMailboxId) return;
    setSavingMoveSetting(true);
    try {
      const updated = await subscriptionsApi.mailboxes.updateMoveToIntentFolders(
        moveMailboxId,
        moveToIntentFolders
      );
      setMailboxItems((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
      setMoveToIntentFolders(updated.move_emails_to_intent_folders);
    } finally {
      setSavingMoveSetting(false);
    }
  };

  const saveAutoReply = async () => {
    if (!replyMailboxId) return;
    setSavingAutoReply(true);
    try {
      const updated = await subscriptionsApi.mailboxes.updateAutoReply(
        replyMailboxId,
        autoReplyEnabled
      );
      setMailboxItems((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
      setAutoReplyEnabled(updated.auto_reply_enabled);
    } finally {
      setSavingAutoReply(false);
    }
  };

  return (
    <Stack gap="sm">
      <PageHeader title="Settings" subtitle="Global configuration for storage and system behavior." />

      {/* ✅ two columns on md+, stacked on mobile */}
      <Grid gutter="sm">
        <Grid.Col span={{ base: 12, md: 6 }}>
          <Paper withBorder radius="md" p="sm" h="100%">
            <Stack gap="xs">
              <Group gap="xs" wrap="nowrap">
                <IconDatabase size={18} />
                <Text fw={700} size="sm">
                  Storage
                </Text>
                {loadingSettings ? <Loader color="teal" size="sm" /> : null}
              </Group>

              <TextInput
                label="Storage location"
                description="Local path or Blob URL"
                placeholder="C:\\data\\emails or https://account.blob.core.windows.net/container"
                value={storageInput}
                onChange={(event) => setStorageInput(event.currentTarget.value)}
                disabled={loadingSettings}
                radius="md"
              />

              <Group justify="space-between" align="center" wrap="wrap">
                <Badge variant="light" color={settings?.storage_location ? "teal" : "gray"}>
                  {settings?.storage_location ? "Saved" : "Not set"}
                </Badge>

                <Button
                  radius="md"
                  size="xs"
                  color="teal"
                  leftSection={<IconDeviceFloppy size={18} />}
                  onClick={() => void saveSettings()}
                  loading={savingSettings}
                  disabled={loadingSettings}
                >
                  Save
                </Button>
              </Group>

              <Text size="xs" c="dimmed" lineClamp={2}>
                {settings?.storage_location ? settings.storage_location : "No storage location saved yet."}
              </Text>
            </Stack>
          </Paper>
        </Grid.Col>

        <Grid.Col span={{ base: 12, md: 6 }}>
          <Paper withBorder radius="md" p="sm" h="100%">
            <Stack gap="xs">
              <Group gap="xs" wrap="nowrap">
                <IconRefresh size={18} />
                <Text fw={700} size="sm">
                  M365 Sync
                </Text>
              </Group>
              <Grid gutter="sm">
                <Grid.Col span={{ base: 12, md: 4 }}>
                  <NumberInput
                    label="Lookback window (hours)"
                    description="Range: 1-48 hours"
                    min={1}
                    max={48}
                    clampBehavior="strict"
                    allowDecimal={false}
                    value={syncLookbackInput}
                    onChange={setSyncLookbackInput}
                    disabled={loadingSettings}
                    radius="md"
                  />
                </Grid.Col>

                <Grid.Col span={{ base: 12, md: 8 }}>
                  <Select
                    label="Mailbox"
                    description="Leave empty for all"
                    placeholder="All mailboxes"
                    data={mailboxes}
                    value={selectedMailbox}
                    onChange={setSelectedMailbox}
                    disabled={loadingSettings}
                    searchable
                    clearable
                    radius="md"
                  />
                </Grid.Col>
              </Grid>

              <Group justify="space-between" align="center" wrap="wrap">
                <Badge variant="light" color={settings?.m365_sync_lookback_hours ? "teal" : "gray"}>
                  {settings?.m365_sync_lookback_hours ? "Saved" : "Not set"}
                </Badge>

                <Group gap="xs">
                  <Button
                    radius="md"
                    size="xs"
                    variant="light"
                    color="teal"
                    onClick={() => void saveLookback()}
                    loading={savingLookback}
                    disabled={loadingSettings}
                  >
                    Save lookback
                  </Button>

                  <Button
                    radius="md"
                    size="xs"
                    color="teal"
                    leftSection={<IconRefresh size={18} />}
                    onClick={() => void syncInboxNow()}
                    loading={syncingInbox}
                    disabled={loadingSettings}
                  >
                    Sync inbox now
                  </Button>
                </Group>
              </Group>

              {syncSummary ? (
                <Text size="xs" c="dimmed">
                  {syncSummary}
                </Text>
              ) : null}
            </Stack>
          </Paper>
        </Grid.Col>

        <Grid.Col span={{ base: 12, md: 4 }}>
          <Paper withBorder radius="md" p="sm" h="100%">
            <Stack gap="xs">
              <Group gap="xs" wrap="nowrap">
                <IconDeviceFloppy size={18} />
                <Text fw={700} size="sm">
                  Export format
                </Text>
              </Group>

              <Select
                label="Mailbox"
                description="Choose the mailbox to configure"
                placeholder="Select mailbox"
                data={mailboxes}
                value={exportMailboxId}
                onChange={setExportMailboxId}
                disabled={loadingSettings}
                searchable
                clearable
                radius="md"
              />

              <Select
                label="File type"
                description="Exports will be saved in this format"
                placeholder="Select file type"
                data={[
                  { value: "csv", label: "CSV" },
                  { value: "xlsx", label: "Excel (.xlsx)" },
                  { value: "json", label: "JSON" },
                ]}
                value={exportFormat}
                onChange={(value) => {
                  if (value === "csv" || value === "xlsx" || value === "json") {
                    setExportFormat(value);
                  }
                }}
                disabled={loadingSettings || !exportMailboxId}
                radius="md"
              />

              <Group justify="space-between" align="center" wrap="wrap">
                <Badge variant="light" color={exportIsDirty ? "yellow" : "teal"}>
                  {exportIsDirty ? "Unsaved" : "Saved"}
                </Badge>

                <Button
                  radius="md"
                  size="xs"
                  color="teal"
                  leftSection={<IconDeviceFloppy size={18} />}
                  onClick={() => void saveExportFormat()}
                  loading={savingExportFormat}
                  disabled={loadingSettings || !exportMailboxId || !exportIsDirty}
                >
                  Save
                </Button>
              </Group>

              <Text size="xs" c="dimmed" lineClamp={2}>
                {selectedExportMailbox
                  ? `Current format: ${selectedExportMailbox.export_format.toUpperCase()}`
                  : "Select a mailbox to set its export format."}
              </Text>
            </Stack>
          </Paper>
        </Grid.Col>

        <Grid.Col span={{ base: 12, md: 4 }}>
          <Paper withBorder radius="md" p="sm" h="100%">
            <Stack gap="xs">
              <Group gap="xs" wrap="nowrap">
                <IconRefresh size={18} />
                <Text fw={700} size="sm">
                  Intent folders
                </Text>
              </Group>

              <Select
                label="Mailbox"
                description="Choose the mailbox to configure"
                placeholder="Select mailbox"
                data={mailboxes}
                value={moveMailboxId}
                onChange={setMoveMailboxId}
                disabled={loadingSettings}
                searchable
                clearable
                radius="md"
              />

              <Switch
                label="Move emails to intent folders"
                description="When enabled, confirmed intents create folders and new emails are auto-moved."
                checked={moveToIntentFolders}
                onChange={(event) => setMoveToIntentFolders(event.currentTarget.checked)}
                disabled={loadingSettings || !moveMailboxId}
              />

              <Group justify="flex-end" align="center" wrap="wrap">
                <Button
                  radius="md"
                  size="xs"
                  color="teal"
                  onClick={() => void saveMoveSetting()}
                  loading={savingMoveSetting}
                  disabled={loadingSettings || !moveMailboxId}
                >
                  Save
                </Button>
              </Group>
            </Stack>
          </Paper>
        </Grid.Col>

        <Grid.Col span={{ base: 12, md: 4 }}>
          <Paper withBorder radius="md" p="sm" h="100%">
            <Stack gap="xs">
              <Group gap="xs" wrap="nowrap">
                <IconRefresh size={18} />
                <Text fw={700} size="sm">
                  Auto-reply
                </Text>
              </Group>

              <Select
                label="Mailbox"
                description="Choose the mailbox to configure"
                placeholder="Select mailbox"
                data={mailboxes}
                value={replyMailboxId}
                onChange={setReplyMailboxId}
                disabled={loadingSettings}
                searchable
                clearable
                radius="md"
              />

              <Switch
                label="Send auto-replies"
                description="When enabled, the system replies after exporting an email."
                checked={autoReplyEnabled}
                onChange={(event) => setAutoReplyEnabled(event.currentTarget.checked)}
                disabled={loadingSettings || !replyMailboxId}
              />

              <Group justify="flex-end" align="center" wrap="wrap">
                <Button
                  radius="md"
                  size="xs"
                  color="teal"
                  onClick={() => void saveAutoReply()}
                  loading={savingAutoReply}
                  disabled={loadingSettings || !replyMailboxId}
                >
                  Save
                </Button>
              </Group>
            </Stack>
          </Paper>
        </Grid.Col>
      </Grid>
    </Stack>
  );
}
