import { useCallback, useEffect, useMemo, useState, Fragment } from "react";
import axios from "axios";
import type { AxiosError } from "axios";
import {
  Button,
  Group,
  Loader,
  Table,
  Text,
  Code,
  Stack,
  TextInput,
  Select,
  Divider,
  Paper,
  Badge,
  Collapse,
  ActionIcon,
  ScrollArea,
  SegmentedControl,
  Tooltip,
  Grid,
  Center
} from "@mantine/core";
import {
  IconTrash,
  IconPlus,
  IconChevronDown,
  IconChevronUp,
  IconPlugConnected,
  IconPlugOff,
} from "@tabler/icons-react";
import { subscriptionsApi } from "../api";
import type { M365Mailbox, M365Subscription } from "../lib/types";
import { ConfirmModal } from "../components/modals/ConfirmModal";
import { PageHeader } from "../components/PageHeader";
import { GLOBAL_REFRESH_EVENT } from "../App";


type subscriptionsApiSuccess =
  | { kind: "ingestion.enable"; data: M365Subscription }
  | { kind: "ingestion.disable"; data: { deleted: string } }
  | { kind: "mailboxes.create"; data: M365Mailbox }
  | { kind: "mailboxes.delete"; data: { deleted: string } }
  | { kind: "mailboxes.mode"; data: M365Mailbox };

type ApiErrorPayload = {
  kind: "error";
  message: string;
  status?: number;
  data?: unknown;
};

type ApiDebugPayload = subscriptionsApiSuccess | ApiErrorPayload;

function extractErrorDetail(data: unknown): string | null {
  if (!data || typeof data !== "object") return null;
  if ("detail" in data) {
    const detail = (data as { detail?: unknown }).detail;
    return typeof detail === "string" ? detail : null;
  }
  return null;
}

function toApiErrorPayload(e: unknown): ApiErrorPayload {
  if (axios.isAxiosError(e)) {
    const err = e as AxiosError<unknown>;
    const detail = extractErrorDetail(err.response?.data);
    return {
      kind: "error",
      message: detail ?? err.message,
      status: err.response?.status,
      data: err.response?.data,
    };
  }
  if (e instanceof Error) return { kind: "error", message: e.message };
  if (typeof e === "string") return { kind: "error", message: e };
  return { kind: "error", message: "Unknown error", data: e };
}

type ExpandedState = Record<string, boolean>; // mailbox.id -> expanded

export function SubscriptionsPage() {
  const [loading, setLoading] = useState(false);

  const [items, setItems] = useState<M365Subscription[]>([]);
  const [mailboxes, setMailboxes] = useState<M365Mailbox[]>([]);

  const [mailboxInput, setMailboxInput] = useState("");
  const [savingMailbox, setSavingMailbox] = useState(false);

  const [selectedMailboxId, setSelectedMailboxId] = useState<string | null>(
    null
  );

  const [mailboxToDeleteId, setMailboxToDeleteId] = useState<string | null>(
    null
  );
  const [deletingMailboxId, setDeletingMailboxId] = useState<string | null>(
    null
  );

  const [updatingModeId, setUpdatingModeId] = useState<string | null>(null);
  const [pendingModeChange, setPendingModeChange] = useState<{
    id: string;
    mailbox: string;
    nextMode: "OBSERVE" | "ACTIVE";
  } | null>(null);

  const [lastResponse, setLastResponse] = useState<ApiDebugPayload | null>(null);
  const [showDebug, setShowDebug] = useState(false);

  const [togglingIngestionMailboxId, setTogglingIngestionMailboxId] =
    useState<string | null>(null);

  const [expanded, setExpanded] = useState<ExpandedState>({});

  const mailboxFromResource = (resource: string): string | null => {
    const marker = "/users/";
    const idx = resource.indexOf(marker);
    if (idx === -1) return null;

    const remainder = resource.slice(idx + marker.length);

    const endIdx =
      remainder.indexOf("/mailFolders") !== -1
        ? remainder.indexOf("/mailFolders")
        : remainder.indexOf("/messages");

    if (endIdx === -1) return null;

    const candidate = remainder.slice(0, endIdx).trim();
    return candidate.includes("@") ? candidate : null;
  };

  const load = useCallback(async (): Promise<void> => {
    setLoading(true);
    try {
      const [subs, boxes] = await Promise.all([
        subscriptionsApi.subscriptions.list(),
        subscriptionsApi.mailboxes.list(),
      ]);

      // Ensure any subscription mailboxes exist as mailbox records
      const existing = new Set(boxes.map((box) => box.mailbox));
      const missing = subs
        .map((sub) => sub.mailbox || mailboxFromResource(sub.resource ?? ""))
        .filter((mailbox): mailbox is string => Boolean(mailbox))
        .filter((mailbox) => !existing.has(mailbox));

      if (missing.length) {
        await Promise.all(
          missing.map((mailbox) => subscriptionsApi.mailboxes.create(mailbox))
        );
        const refreshed = await subscriptionsApi.mailboxes.list();
        setMailboxes(refreshed);
      } else {
        setMailboxes(boxes);
      }

      setItems(subs);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const handler = () => void load();
    window.addEventListener(GLOBAL_REFRESH_EVENT, handler);
    return () => window.removeEventListener(GLOBAL_REFRESH_EVENT, handler);
  }, [load]);


  useEffect(() => {
    void load();
  }, [load]);

  const subscriptionByMailbox = useMemo(() => {
    const map = new Map<string, M365Subscription>();
    for (const sub of items) {
      const mailbox = sub.mailbox || mailboxFromResource(sub.resource ?? "");
      if (mailbox) map.set(mailbox, sub);
    }
    return map;
  }, [items]);

  const subscribedMailboxes = useMemo(
    () => new Set(subscriptionByMailbox.keys()),
    [subscriptionByMailbox]
  );

  const mailboxOptions = useMemo(
    () => mailboxes.map((m) => ({ value: m.id, label: m.mailbox })),
    [mailboxes]
  );

  const mailboxDeleteOptions = useMemo(
    () => mailboxes.map((m) => ({ value: m.id, label: m.mailbox })),
    [mailboxes]
  );

  const selectedMailbox = useMemo(
    () =>
      selectedMailboxId
        ? mailboxes.find((m) => m.id === selectedMailboxId)
        : undefined,
    [selectedMailboxId, mailboxes]
  );

  const selectedMailboxIsIngesting = useMemo(() => {
    if (!selectedMailbox) return false;
    return subscribedMailboxes.has(selectedMailbox.mailbox);
  }, [selectedMailbox, subscribedMailboxes]);

  const mailboxToDelete = useMemo(
    () =>
      mailboxToDeleteId
        ? mailboxes.find((m) => m.id === mailboxToDeleteId)
        : undefined,
    [mailboxToDeleteId, mailboxes]
  );

  const mailboxToDeleteHasIngestion = useMemo(() => {
    if (!mailboxToDelete) return false;
    return subscribedMailboxes.has(mailboxToDelete.mailbox);
  }, [mailboxToDelete, subscribedMailboxes]);

  async function addMailbox(): Promise<void> {
    const trimmed = mailboxInput.trim();
    if (!trimmed) return;

    setSavingMailbox(true);
    setLastResponse(null);
    try {
      const data = await subscriptionsApi.mailboxes.create(trimmed);
      setLastResponse({ kind: "mailboxes.create", data });
      setShowDebug(true);
      setMailboxInput("");
      await load();
    } catch (e: unknown) {
      setLastResponse(toApiErrorPayload(e));
      setShowDebug(true);
    } finally {
      setSavingMailbox(false);
    }
  }

  async function deleteMailbox(mailboxId: string): Promise<void> {
    setLastResponse(null);
    setDeletingMailboxId(mailboxId);
    try {
      const data = await subscriptionsApi.mailboxes.delete(mailboxId);
      setLastResponse({ kind: "mailboxes.delete", data });
      setShowDebug(true);

      if (selectedMailboxId === mailboxId) setSelectedMailboxId(null);
      if (mailboxToDeleteId === mailboxId) setMailboxToDeleteId(null);

      await load();
    } catch (e: unknown) {
      setLastResponse(toApiErrorPayload(e));
      setShowDebug(true);
    } finally {
      setDeletingMailboxId(null);
    }
  }

  async function enableIngestionForSelected(): Promise<void> {
    if (!selectedMailbox) {
      setLastResponse({ kind: "error", message: "Select a mailbox first" });
      setShowDebug(true);
      return;
    }
    if (selectedMailboxIsIngesting) return;

    setLastResponse(null);
    setTogglingIngestionMailboxId(selectedMailbox.id);
    try {
      const data = await subscriptionsApi.subscriptions.create(selectedMailbox.mailbox);
      setLastResponse({ kind: "ingestion.enable", data });
      setShowDebug(true);
      await load();
    } catch (e: unknown) {
      setLastResponse(toApiErrorPayload(e));
      setShowDebug(true);
    } finally {
      setTogglingIngestionMailboxId(null);
    }
  }

  async function toggleIngestion(mailbox: M365Mailbox): Promise<void> {
    const existingSub = subscriptionByMailbox.get(mailbox.mailbox);

    setLastResponse(null);
    setTogglingIngestionMailboxId(mailbox.id);
    try {
      if (!existingSub) {
        const data = await subscriptionsApi.subscriptions.create(mailbox.mailbox);
        setLastResponse({ kind: "ingestion.enable", data });
      } else {
        const data = await subscriptionsApi.subscriptions.delete(existingSub.subscription_id);
        setLastResponse({ kind: "ingestion.disable", data });
      }
      setShowDebug(true);
      await load();
    } catch (e: unknown) {
      setLastResponse(toApiErrorPayload(e));
      setShowDebug(true);
    } finally {
      setTogglingIngestionMailboxId(null);
    }
  }

  async function updateMailboxMode(
    mailboxId: string,
    mode: "OBSERVE" | "ACTIVE"
  ): Promise<void> {
    setUpdatingModeId(mailboxId);
    setLastResponse(null);
    try {
      const data = await subscriptionsApi.mailboxes.updateMode(mailboxId, mode);
      setMailboxes((prev) => prev.map((m) => (m.id === mailboxId ? data : m)));
      setLastResponse({ kind: "mailboxes.mode", data });
      setShowDebug(true);
    } catch (e: unknown) {
      setLastResponse(toApiErrorPayload(e));
      setShowDebug(true);
    } finally {
      setUpdatingModeId(null);
    }
  }

  function requestModeChange(
    id: string,
    mailbox: string,
    mode: "OBSERVE" | "ACTIVE"
  ) {
    setPendingModeChange({ id, mailbox, nextMode: mode });
  }

  async function confirmModeChange() {
    if (!pendingModeChange) return;
    await updateMailboxMode(pendingModeChange.id, pendingModeChange.nextMode);
    setPendingModeChange(null);
  }

  function toggleDetails(mailboxId: string) {
    setExpanded((prev) => ({ ...prev, [mailboxId]: !prev[mailboxId] }));
  }

  const subscribedCount = subscribedMailboxes.size;

  return (
    <Stack gap="sm">
      <PageHeader
        title="Mailboxes & ingestion"
        subtitle="Create mailbox records, manage Graph subscriptions, and control Observe/Active mode."
        badges={
          <>
            <Badge variant="light">{mailboxes.length} mailboxes</Badge>
            <Badge variant="light" color="grape">{subscribedCount} ingesting</Badge>
          </>
        }
      />

      <ConfirmModal
        opened={Boolean(pendingModeChange)}
        title="Confirm mode change"
        message={
          pendingModeChange
            ? `Switch mailbox ${pendingModeChange.mailbox} to ${pendingModeChange.nextMode === "ACTIVE" ? "Active" : "Observe"
            }?`
            : ""
        }
        onClose={() => setPendingModeChange(null)}
        onConfirm={confirmModeChange}
        loading={updatingModeId === pendingModeChange?.id}
      />

      <Grid gutter="xs">
        {/* LEFT COLUMN */}
        <Grid.Col span={{ base: 12, md: 3 }}>
          <Paper withBorder radius="md" p="sm">
            <Stack gap="xs">
              {/* Add mailbox */}
              <Stack gap="xs">
                <Group justify="space-between">
                  <Text fw={700} size="sm">
                    Add mailbox
                  </Text>
                </Group>

                <TextInput
                  label="Mailbox address"
                  radius="md"
                  placeholder="user@domain.com"
                  value={mailboxInput}
                  onChange={(event) => setMailboxInput(event.currentTarget.value)}
                />

                <Button
                  radius="md"
                  fullWidth
                  leftSection={<IconPlus size={18} />}
                  onClick={addMailbox}
                  loading={savingMailbox}
                  disabled={!mailboxInput.trim()}
                >
                  Add mailbox
                </Button>
              </Stack>

              <Divider />

              {/* Enable ingestion */}
              <Stack gap="xs">
                <Text fw={700} size="sm">
                  Enable ingestion
                </Text>

                <Select
                  label="Mailbox"
                  radius="md"
                  placeholder="Choose mailbox"
                  data={mailboxOptions}
                  value={selectedMailboxId}
                  onChange={setSelectedMailboxId}
                  nothingFoundMessage="No mailboxes yet"
                />

                <Tooltip
                  label={
                    selectedMailboxIsIngesting
                      ? "Already ingesting"
                      : "Enable ingestion for selected mailbox"
                  }
                  disabled={!selectedMailboxIsIngesting}
                  withArrow
                >

                  <Button
                    radius="md"
                    fullWidth
                    leftSection={<IconPlugConnected size={18} />}
                    onClick={() => void enableIngestionForSelected()}
                    loading={
                      Boolean(selectedMailboxId) &&
                      togglingIngestionMailboxId === selectedMailboxId
                    }
                    disabled={!selectedMailboxId || selectedMailboxIsIngesting}
                  >
                    Enable ingestion
                  </Button>
                </Tooltip>
              </Stack>

              <Divider />

              {/* Delete mailbox record */}
              <Stack gap="xs">
                <Text fw={700} size="sm">
                  Delete mailbox record
                </Text>

                <Select
                  label="Mailbox"
                  radius="md"
                  placeholder="Choose mailbox"
                  data={mailboxDeleteOptions}
                  value={mailboxToDeleteId}
                  onChange={setMailboxToDeleteId}
                  nothingFoundMessage="No mailboxes yet"
                />

                <Tooltip
                  label={
                    mailboxToDeleteHasIngestion
                      ? "This mailbox is ingesting. Disable ingestion first."
                      : "Deletes only the mailbox record in your DB."
                  }
                  disabled={!mailboxToDeleteHasIngestion}
                  withArrow
                >
                  <div>
                    <Button
                      variant="light"
                      color="red"
                      radius="md"
                      fullWidth
                      leftSection={<IconTrash size={18} />}
                      loading={
                        Boolean(mailboxToDeleteId) &&
                        deletingMailboxId === mailboxToDeleteId
                      }
                      disabled={!mailboxToDeleteId || mailboxToDeleteHasIngestion}
                      onClick={() => mailboxToDeleteId && void deleteMailbox(mailboxToDeleteId)}
                    >
                      Delete mailbox
                    </Button>
                  </div>
                </Tooltip>
              </Stack>
            </Stack>
          </Paper>
        </Grid.Col>

        {/* RIGHT COLUMN */}
        <Grid.Col span={{ base: 12, md: 9 }}>
          <Paper withBorder radius="md" p="md">
            <Group justify="space-between" mb="sm" wrap="wrap">
              <Text fw={700}>Ingestion</Text>
              {loading ? <Badge variant="light" color="teal">Loading…</Badge> : null}
            </Group>

            {loading ? (
              <Group justify="center" py="xl">
                <Loader color="teal" />
              </Group>
            ) : mailboxes.length === 0 ? (
              <Text c="dimmed">No mailboxes found. Add a mailbox to start.</Text>
            ) : (
              <ScrollArea h={460} offsetScrollbars>
                <Table striped highlightOnHover withTableBorder withColumnBorders>
                  <Table.Thead>
                    <Table.Tr>
                      <Table.Th style={{ width: 44 }} />
                      <Table.Th>Mailbox</Table.Th>
                      <Table.Th>Mode</Table.Th>
                      <Table.Th>Ingestion</Table.Th>
                      <Table.Th>Expires</Table.Th>
                      <Table.Th />
                    </Table.Tr>
                  </Table.Thead>

                  <Table.Tbody>
                    {mailboxes.map((m) => {
                      const sub = subscriptionByMailbox.get(m.mailbox);
                      const isIngesting = Boolean(sub);
                      const isExpanded = Boolean(expanded[m.id]);

                      return (
                        <Fragment key={m.id}>
                          <Table.Tr>
                            <Table.Td>
                              <ActionIcon
                                variant="subtle"
                                onClick={() => toggleDetails(m.id)}
                                aria-label="Toggle details"
                              >
                                {isExpanded ? (
                                  <IconChevronUp size={18} />
                                ) : (
                                  <IconChevronDown size={18} />
                                )}
                              </ActionIcon>
                            </Table.Td>

                            <Table.Td>
                              <Text size="sm" fw={600}>{m.mailbox}</Text>
                            </Table.Td>

                            <Table.Td>
                              <SegmentedControl
                                fullWidth
                                size="sm"
                                radius="xl"
                                value={m.mode}
                                data={[
                                  {
                                    value: "OBSERVE",
                                    label: (
                                      <Tooltip label="Observe (no actions executed)" withArrow>
                                        <Center>
                                          <span style={{ fontSize: 20, lineHeight: 1 }}>👁️</span>
                                        </Center>
                                      </Tooltip>
                                    ),
                                  },
                                  {
                                    value: "ACTIVE",
                                    label: (
                                      <Tooltip label="Active (actions may run)" withArrow>
                                        <Center>
                                          <span style={{ fontSize: 20, lineHeight: 1 }}>⚡</span>
                                        </Center>
                                      </Tooltip>
                                    ),
                                  },
                                ]}
                                onChange={(value) =>
                                  requestModeChange(m.id, m.mailbox, value as "OBSERVE" | "ACTIVE")
                                }
                                disabled={updatingModeId === m.id}
                              />
                            </Table.Td>

                            <Table.Td>
                              {isIngesting ? (
                                <Badge
                                  variant="light"
                                  color="green"
                                  leftSection={<IconPlugConnected size={18} />}
                                >
                                  Enabled
                                </Badge>
                              ) : (
                                <Badge
                                  variant="light"
                                  color="gray"
                                  leftSection={<IconPlugOff size={18} />}
                                >
                                  Disabled
                                </Badge>
                              )}
                            </Table.Td>

                            <Table.Td>
                              <Text size="xs">
                                {sub?.expiration_utc ? (
                                  new Date(sub.expiration_utc).toLocaleString()
                                ) : (
                                  <Text c="dimmed">-</Text>
                                )}
                              </Text>
                            </Table.Td>

                            <Table.Td>
                              <Group
                                gap="xs"
                                justify="flex-end"
                                wrap="nowrap"
                              >
                                <Tooltip
                                  label={
                                    isIngesting ? "Disable" : "Enable"
                                  }
                                  withArrow
                                >
                                  <ActionIcon
                                    radius="md"
                                    variant={isIngesting ? "light" : "filled"}
                                    color={isIngesting ? "red" : "green"}
                                    loading={togglingIngestionMailboxId === m.id}
                                    onClick={() => void toggleIngestion(m)}
                                  >
                                    {isIngesting ? (
                                      <IconPlugOff size={18} />
                                    ) : (
                                      <IconPlugConnected size={18} />
                                    )}
                                  </ActionIcon>
                                </Tooltip>
                                <Tooltip
                                  label={
                                    isIngesting
                                      ? "Disable ingestion first (subscription must be removed)."
                                      : "Delete mailbox record (DB only)"
                                  }
                                  withArrow
                                >
                                  <ActionIcon
                                    radius="md"
                                    color="red"
                                    disabled={isIngesting}
                                    loading={deletingMailboxId === m.id}
                                    onClick={() => void deleteMailbox(m.id)}
                                  >
                                    <IconTrash size={18} />
                                  </ActionIcon>
                                </Tooltip>
                              </Group>
                            </Table.Td>
                          </Table.Tr>

                          <Table.Tr>
                            <Table.Td colSpan={7} style={{ paddingTop: 0 }}>
                              <Collapse in={isExpanded}>
                                <Paper withBorder radius="md" p="sm" mt="xs">
                                  <Stack gap={6}>
                                    <Text fw={600} size="sm">
                                      Ingestion details
                                    </Text>

                                    {!sub ? (
                                      <Text size="sm" c="dimmed">
                                        Ingestion is disabled (no active Graph subscription).
                                      </Text>
                                    ) : (
                                      <>
                                        <Group gap="xs" wrap="wrap">
                                          <Text size="sm" c="dimmed">
                                            Subscription id:
                                          </Text>
                                          <Code>{sub.subscription_id}</Code>
                                        </Group>

                                        <Group gap="xs" wrap="wrap">
                                          <Text size="sm" c="dimmed">
                                            Change type:
                                          </Text>
                                          <Text size="sm">{sub.change_type}</Text>
                                        </Group>

                                        <Group gap="xs" wrap="wrap">
                                          <Text size="sm" c="dimmed">
                                            Resource:
                                          </Text>
                                          <Code style={{ maxWidth: "100%" }}>
                                            {sub.resource ?? "—"}
                                          </Code>
                                        </Group>

                                        <Group gap="xs" wrap="wrap">
                                          <Text size="sm" c="dimmed">
                                            Expires:
                                          </Text>
                                          <Text size="xs">
                                            {sub.expiration_utc
                                              ? new Date(
                                                sub.expiration_utc
                                              ).toLocaleString()
                                              : "-"}
                                          </Text>
                                        </Group>
                                      </>
                                    )}
                                  </Stack>
                                </Paper>
                              </Collapse>
                            </Table.Td>
                          </Table.Tr>
                        </Fragment>
                      );
                    })}
                  </Table.Tbody>
                </Table>

                {/* Debug */}
                {lastResponse ? (
                  <>
                    <Divider />
                    <Group justify="space-between" align="center">
                      <Text fw={700} size="sm">
                        Last API response
                      </Text>
                      <Button
                        size="xs"
                        variant="subtle"
                        onClick={() => setShowDebug((s) => !s)}
                      >
                        {showDebug ? "Hide" : "Show"}
                      </Button>
                    </Group>

                    <Collapse in={showDebug}>
                      <Code block mt="sm" mah={220} style={{ overflow: "auto" }}>
                        {JSON.stringify(lastResponse, null, 2)}
                      </Code>
                    </Collapse>
                  </>
                ) : null}
              </ScrollArea>
            )}
          </Paper>
        </Grid.Col>
      </Grid>
    </Stack>
  );
}
