import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ActionIcon,
  Badge,
  Button,
  Center,
  Group,
  Grid,
  Loader,
  Paper,
  Popover,
  ScrollArea,
  Select,
  Stack,
  Table,
  Text,
  TextInput,
  Textarea,
  Tooltip,
} from "@mantine/core";
import {
  IconListDetails,
  IconMailbox,
  IconPencil,
  IconPlus,
  IconSearch,
  IconSparkles,
} from "@tabler/icons-react";
import { intentsApi, subscriptionsApi } from "../api";
import type { IntentItem, M365Mailbox } from "../lib/types";
import { ConfirmModal } from "../components/modals/ConfirmModal";
import { PageHeader } from "../components/PageHeader";
import { GLOBAL_REFRESH_EVENT } from "../App";
import { FieldConfigModal } from "../components/modals/FieldConfigModal";
import { EditIntentModal } from "../components/modals/EditIntentModal";

export function IntentsPage() {
  const [loadingIntents, setLoadingIntents] = useState(false);
  const [intents, setIntents] = useState<IntentItem[]>([]);

  const [mailboxes, setMailboxes] = useState<M365Mailbox[]>([]);
  const [selectedMailboxIdForCreate, setSelectedMailboxIdForCreate] = useState<string | null>(
    null
  );

  const [creatingIntent, setCreatingIntent] = useState(false);
  const [newIntentName, setNewIntentName] = useState("");
  const [newIntentDescription, setNewIntentDescription] = useState("");
  const [newIntentExamples, setNewIntentExamples] = useState("");

  const [intentQuery, setIntentQuery] = useState("");

  const [editOpened, setEditOpened] = useState(false);
  const [editIntent, setEditIntent] = useState<IntentItem | null>(null);
  const [savingEdit, setSavingEdit] = useState(false);

  const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false);
  const [deletingIntent, setDeletingIntent] = useState(false);
  const [replacementIntentId, setReplacementIntentId] = useState<string | null>(null);
  const [reassigningIntent, setReassigningIntent] = useState(false);

  const [configOpened, setConfigOpened] = useState(false);
  const [configIntent, setConfigIntent] = useState<IntentItem | null>(null);
  const [fieldPopoverOpen, setFieldPopoverOpen] = useState<Record<string, boolean>>({});

  useEffect(() => {
    void subscriptionsApi.mailboxes
      .list()
      .then(setMailboxes)
      .catch(() => setMailboxes([]));
  }, []);

  const loadIntents = useCallback(async () => {
    setLoadingIntents(true);
    try {
      const data = await intentsApi.list();
      setIntents(data);
    } finally {
      setLoadingIntents(false);
    }
  }, []);

  useEffect(() => {
    void loadIntents();
  }, [loadIntents]);

  useEffect(() => {
    const handler = () => void loadIntents();
    window.addEventListener(GLOBAL_REFRESH_EVENT, handler);
    return () => window.removeEventListener(GLOBAL_REFRESH_EVENT, handler);
  }, [loadIntents]);

  const parseExamples = (value: string) =>
    value
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean);

  const createIntent = async () => {
    const name = newIntentName.trim();
    if (!name) return;
    if (!selectedMailboxIdForCreate) return;

    setCreatingIntent(true);
    try {
      await intentsApi.create({
        mailbox_id: selectedMailboxIdForCreate,
        name,
        description: newIntentDescription.trim(),
        examples: parseExamples(newIntentExamples),
      });

      setNewIntentName("");
      setNewIntentDescription("");
      setNewIntentExamples("");
      await loadIntents();
    } finally {
      setCreatingIntent(false);
    }
  };

  const openEdit = (intent: IntentItem) => {
    setEditIntent(intent);
    setReplacementIntentId(null);
    setEditOpened(true);
  };

  const saveEdit = async (payload: { name: string; description: string; examples: string[] }) => {
    if (!editIntent) return;
    setSavingEdit(true);
    try {
      await intentsApi.update(editIntent.id, payload);
      setEditOpened(false);
      await loadIntents();
    } finally {
      setSavingEdit(false);
    }
  };

  const confirmDelete = (replacementId: string | null) => {
    if (!editIntent) return;
    setReplacementIntentId(replacementId);
    setDeleteConfirmOpen(true);
  };

  const deleteIntent = async () => {
    if (!editIntent) return;
    if (!replacementIntentId) return;

    setDeletingIntent(true);
    try {
      setReassigningIntent(true);
      await intentsApi.reassign(editIntent.id, replacementIntentId);
      setReassigningIntent(false);
      await intentsApi.delete(editIntent.id);
      setDeleteConfirmOpen(false);
      setEditOpened(false);
      await loadIntents();
    } finally {
      setReassigningIntent(false);
      setDeletingIntent(false);
    }
  };

  function openConfig(intent: IntentItem) {
    setConfigIntent(intent);
    setConfigOpened(true);
  }

  function setFieldPopover(intentId: string, open: boolean) {
    setFieldPopoverOpen((prev) => ({ ...prev, [intentId]: open }));
  }

  const filteredIntents = useMemo(() => {
    const q = intentQuery.trim().toLowerCase();
    if (!q) return intents;
    return intents.filter((i) => {
      const hay = `${i.mailbox} ${i.name} ${i.description ?? ""}`.toLowerCase();
      return hay.includes(q);
    });
  }, [intents, intentQuery]);

  const intentsRows = useMemo(() => {
    if (!filteredIntents.length) return null;

    return filteredIntents.map((intent) => (
      <Table.Tr key={intent.id}>
        <Table.Td>
          <Group gap={6} wrap="nowrap">
            <IconMailbox size={16} />
            <Text size="sm" lineClamp={1}>
              {intent.mailbox}
            </Text>
          </Group>
        </Table.Td>

        <Table.Td>
          <Text size="sm" fw={600} lineClamp={1}>
            {intent.name}
          </Text>
          {intent.description ? (
            <Text size="xs" c="dimmed" lineClamp={1}>
              {intent.description}
            </Text>
          ) : null}
        </Table.Td>

        <Table.Td>
          <Badge variant="light" color="teal">
            {intent.examples?.length ?? 0}
          </Badge>
        </Table.Td>

        <Table.Td>
          <Popover
            width={260}
            position="bottom"
            withArrow
            opened={Boolean(fieldPopoverOpen[intent.id])}
          >
            <Popover.Target>
              <div
                onMouseEnter={() => setFieldPopover(intent.id, true)}
                onMouseLeave={() => setFieldPopover(intent.id, false)}
                style={{ display: "inline-flex" }}
              >
                <Badge
                  variant="light"
                  color={intent.field_count ? "grape" : "gray"}
                  style={{ cursor: intent.field_count ? "pointer" : "default" }}
                >
                  {intent.field_count}
                </Badge>
              </div>
            </Popover.Target>

            <Popover.Dropdown
              onMouseEnter={() => setFieldPopover(intent.id, true)}
              onMouseLeave={() => setFieldPopover(intent.id, false)}
            >
              <Stack gap="xs">
                <Text fw={600} size="sm">
                  Fields to extract
                </Text>
                {intent.field_names.length ? (
                  <Stack gap={4}>
                    {intent.field_names.map((name) => (
                      <Text key={name} size="sm">
                        {name}
                      </Text>
                    ))}
                  </Stack>
                ) : (
                  <Text size="sm" c="dimmed">
                    No fields configured yet.
                  </Text>
                )}
              </Stack>
            </Popover.Dropdown>
          </Popover>
        </Table.Td>

        <Table.Td>
          <Group gap="xs" justify="flex-end" wrap="nowrap">
            <Tooltip label="Configure extraction fields" withArrow>
              <ActionIcon
                variant="outline"
                radius="md"
                color="violet"
                onClick={() => openConfig(intent)}
                aria-label="Configure extraction fields"
              >
                <IconListDetails size={16} />
              </ActionIcon>
            </Tooltip>

            <Tooltip label="Edit intent" withArrow>
              <ActionIcon
                variant="outline"
                radius="md"
                color="orange"
                onClick={() => openEdit(intent)}
                aria-label="Edit intent"
              >
                <IconPencil size={16} />
              </ActionIcon>
            </Tooltip>
          </Group>
        </Table.Td>
      </Table.Tr>
    ));
  }, [filteredIntents, fieldPopoverOpen]);

  const mailboxOptions = useMemo(
    () => mailboxes.map((m) => ({ value: m.id, label: m.mailbox })),
    [mailboxes]
  );

  return (
    <Stack gap="sm">
      <ConfirmModal
        opened={deleteConfirmOpen}
        title="Delete intent"
        message={
          editIntent
            ? `Delete intent '${editIntent.name}' in mailbox '${editIntent.mailbox}'? This will reassign recent emails and remove it from the intent table.`
            : "Delete intent?"
        }
        confirmLabel="Delete"
        loading={deletingIntent || reassigningIntent}
        onConfirm={() => void deleteIntent()}
        onClose={() => setDeleteConfirmOpen(false)}
      />

      <FieldConfigModal opened={configOpened} onClose={() => setConfigOpened(false)} intent={configIntent} />

      {/* extracted modal */}
      <EditIntentModal
        opened={editOpened}
        onClose={() => setEditOpened(false)}
        intent={editIntent}
        intents={intents}
        saving={savingEdit}
        onSave={(payload) => void saveEdit(payload)}
        onRequestDelete={(replacementId) => confirmDelete(replacementId)}
      />

      <PageHeader
        title="Intents & extraction"
        subtitle="Mailbox-scoped intent taxonomy and extracted fields."
        badges={
          <Badge variant="light" color={intents.length ? "teal" : "gray"}>
            {intents.length ? `${intents.length} intents` : "No intents"}
          </Badge>
        }
      />

      <Grid gutter="sm">
        <Grid.Col span={{ base: 12, md: 4, lg: 3 }}>
          <Paper withBorder radius="md" p="sm">
            <Stack gap="xs">
              <Group gap="xs" wrap="nowrap">
                <IconSparkles size={18} color="purple" />
                <Text fw={700} size="sm">
                  Create intent
                </Text>
                {loadingIntents ? <Loader color="teal" size="sm" /> : null}
              </Group>

              <Select
                label="Mailbox"
                placeholder="Choose mailbox"
                data={mailboxOptions}
                value={selectedMailboxIdForCreate}
                onChange={setSelectedMailboxIdForCreate}
                searchable
                nothingFoundMessage="No mailboxes yet"
                radius="md"
              />

              <TextInput
                label="New intent name"
                description="Lowercase words; spaces/underscores/dashes are ok"
                placeholder="intent name"
                value={newIntentName}
                onChange={(event) => setNewIntentName(event.currentTarget.value)}
              />

              <TextInput
                label="Description"
                placeholder="Short description"
                value={newIntentDescription}
                onChange={(event) => setNewIntentDescription(event.currentTarget.value)}
              />

              <Textarea
                label="Examples (one per line)"
                placeholder="example 1\nexample 2"
                minRows={5}
                value={newIntentExamples}
                onChange={(event) => setNewIntentExamples(event.currentTarget.value)}
              />

              <Group justify="space-between" align="center" wrap="wrap">
                <Text size="xs" c="dimmed">
                  Mailbox-scoped: same intent name can exist in multiple mailboxes.
                </Text>

                <Button
                  color="teal"
                  size="xs"
                  leftSection={<IconPlus size={16} />}
                  onClick={() => void createIntent()}
                  loading={creatingIntent}
                  disabled={!selectedMailboxIdForCreate || !newIntentName.trim()}
                  radius="md"
                >
                  Add
                </Button>
              </Group>
            </Stack>
          </Paper>
        </Grid.Col>

        <Grid.Col span={{ base: 12, md: 8, lg: 9 }}>
          <Paper withBorder radius="md" p="sm">
            <Text fw={700}>Manage</Text>
            <TextInput
              leftSection={<IconSearch size={16} />}
              placeholder="Search mailbox, intent, description…"
              value={intentQuery}
              onChange={(e) => setIntentQuery(e.currentTarget.value)}
              mb="sm"
              radius="md"
            />

            {loadingIntents ? (
              <Center py="md">
                <Loader color="teal" size="sm" />
              </Center>
            ) : intentsRows ? (
              <ScrollArea h={420} offsetScrollbars>
                <Table withTableBorder striped highlightOnHover>
                  <Table.Thead>
                    <Table.Tr>
                      <Table.Th style={{ width: 220 }}>Mailbox</Table.Th>
                      <Table.Th>Intent</Table.Th>
                      <Table.Th style={{ width: 120 }}>Examples</Table.Th>
                      <Table.Th style={{ width: 140 }}>Fields to extract</Table.Th>
                      <Table.Th style={{ width: 120 }} />
                    </Table.Tr>
                  </Table.Thead>
                  <Table.Tbody>{intentsRows}</Table.Tbody>
                </Table>
              </ScrollArea>
            ) : (
              <Text c="dimmed" size="sm">
                {intentQuery.trim() ? "No matches." : "No intents yet."}
              </Text>
            )}
          </Paper>
        </Grid.Col>
      </Grid>
    </Stack>
  );
}
