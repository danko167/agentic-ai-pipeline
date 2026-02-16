import { Fragment, useEffect, useMemo, useState } from "react";
import {
  Modal,
  Stack,
  Text,
  Group,
  Button,
  Paper,
  ScrollArea,
  Table,
  TextInput,
  Switch,
  ActionIcon,
  Tooltip,
  Divider,
  Collapse,
  Badge,
  Grid,
  Loader,
} from "@mantine/core";
import {
  IconPlus,
  IconTrash,
  IconChevronDown,
  IconChevronRight,
  IconDeviceFloppy,
  IconInfoCircle,
  IconListDetails,
  IconMailbox,
  IconTarget,
} from "@tabler/icons-react";
import { subscriptionsApi } from "../../api";
import type { IntentItem, MailboxFieldConfig } from "../../lib/types";

type FieldConfigUI = MailboxFieldConfig & {
  ui_id: string;
  expanded?: boolean;
  examples_text?: string; // <-- UI-only raw input
};

function withUiIds(fields: MailboxFieldConfig[] | null | undefined): FieldConfigUI[] {
  return (fields ?? []).map((f) => ({
    ...f,
    ui_id: crypto.randomUUID(),
    expanded: false,
    examples_text: (f.examples ?? []).join(", "),
  }));
}

function sanitizeFields(fields: FieldConfigUI[]): MailboxFieldConfig[] {
  return fields
    .map((field) => {
      const examples =
        field.examples_text != null
          ? field.examples_text
            .split(",")
            .map((e) => e.trim())
            .filter(Boolean)
          : field.examples?.map((e) => e.trim()).filter(Boolean);

      const status: MailboxFieldConfig["status"] =
        field.status === "suggested"
          ? "suggested"
          : field.status === "confirmed"
            ? "confirmed"
            : undefined;

      return {
        name: field.name.trim(),
        type: field.type?.trim() || undefined,
        description: field.description?.trim() || undefined,
        required: Boolean(field.required),
        pattern: field.pattern?.trim() || undefined,
        hint: field.hint?.trim() || undefined,
        examples: examples && examples.length ? examples : undefined,
        status,
      };
    })
    .filter((f) => f.name);
}

export function FieldConfigModal({
  opened,
  onClose,
  intent,
}: {
  opened: boolean;
  onClose: () => void;
  intent: IntentItem | null;
}) {
  const [fieldConfig, setFieldConfig] = useState<FieldConfigUI[]>([]);
  const [loadingFields, setLoadingFields] = useState(false);
  const [savingFields, setSavingFields] = useState(false);
  const [loadedSnapshot, setLoadedSnapshot] = useState<string>("");

  const mailboxId = intent?.mailbox_id ?? null;
  const intentId = intent?.id ?? null;

  const canEdit = Boolean(mailboxId && intentId);

  useEffect(() => {
    if (!opened) return;

    // reset per-open
    setFieldConfig([]);
    setLoadedSnapshot("");
    setLoadingFields(false);
    setSavingFields(false);

    if (!mailboxId || !intentId) return;

    setLoadingFields(true);
    subscriptionsApi.mailboxes
      .getIntentFields(mailboxId, intentId)
      .then((config) => {
        const ui = withUiIds(config.field_config);
        setFieldConfig(ui);
        setLoadedSnapshot(JSON.stringify(sanitizeFields(ui)));
      })
      .catch(() => {
        setFieldConfig([]);
        setLoadedSnapshot(JSON.stringify([]));
      })
      .finally(() => setLoadingFields(false));
  }, [opened, mailboxId, intentId]);

  const hasUnsavedChanges = useMemo(() => {
    if (!canEdit) return false;
    return JSON.stringify(sanitizeFields(fieldConfig)) !== loadedSnapshot;
  }, [canEdit, fieldConfig, loadedSnapshot]);

  const confirmedFields = useMemo(
    () => fieldConfig.filter((field) => field.status !== "suggested"),
    [fieldConfig]
  );

  const suggestedFields = useMemo(
    () => fieldConfig.filter((field) => field.status === "suggested"),
    [fieldConfig]
  );

  function updateFieldById(id: string, patch: Partial<FieldConfigUI>) {
    setFieldConfig((prev) => prev.map((f) => (f.ui_id === id ? { ...f, ...patch } : f)));
  }

  function toggleExpandedById(id: string) {
    setFieldConfig((prev) =>
      prev.map((f) => (f.ui_id === id ? { ...f, expanded: !f.expanded } : f))
    );
  }

  function addField() {
    setFieldConfig((prev) => [
      ...prev,
      {
        ui_id: crypto.randomUUID(),
        expanded: true,
        name: "",
        type: "",
        description: "",
        required: false,
        pattern: "",
        hint: "",
        examples: [],
        examples_text: "",
      },
    ]);
  }

  function removeFieldById(id: string) {
    setFieldConfig((prev) => prev.filter((f) => f.ui_id !== id));
  }

  function acceptSuggestedField(id: string) {
    setFieldConfig((prev) =>
      prev.map((f) => (f.ui_id === id ? { ...f, status: undefined, expanded: true } : f))
    );
  }

  function rejectSuggestedField(id: string) {
    setFieldConfig((prev) => prev.filter((f) => f.ui_id !== id));
  }

  async function saveFieldConfig() {
    if (!mailboxId || !intentId) return;

    const sanitized = sanitizeFields(fieldConfig);

    setSavingFields(true);
    try {
      const updated = await subscriptionsApi.mailboxes.updateIntentFields(mailboxId, intentId, sanitized);
      const ui = withUiIds(updated.field_config);
      setFieldConfig(ui);
      setLoadedSnapshot(JSON.stringify(sanitizeFields(ui)));
    } finally {
      setSavingFields(false);
    }
  }

  return (
    <Modal
      opened={opened}
      onClose={onClose}
      size="80%"
      radius="md"
      padding="sm"
      overlayProps={{ backgroundOpacity: 0.55, blur: 4 }}
      title={
        <Group justify="space-between" align="center" wrap="nowrap">
          <Group gap="xs" wrap="nowrap" style={{ minWidth: 0 }}>
            <IconListDetails size={28} />
            <Stack gap={2} style={{ minWidth: 0 }}>
              <Text fw={800} size="lg" lineClamp={1}>
                Field extraction config
              </Text>
              <Text size="sm" c="dimmed" lineClamp={1}>
                Configure extracted fields for a mailbox-scoped intent.
              </Text>
            </Stack>
          </Group>

          <Group gap="xs" wrap="wrap">
            {intent ? (
              <>
                <Badge variant="light" color="teal" leftSection={<IconMailbox size={14} />}>
                  {intent.mailbox}
                </Badge>
                <Badge variant="light" color="grape" leftSection={<IconTarget size={14} />}>
                  {intent.name}
                </Badge>
              </>
            ) : (
              <Badge variant="light" color="gray">
                No intent selected
              </Badge>
            )}

            {hasUnsavedChanges ? (
              <Badge color="yellow" variant="light">
                Unsaved changes
              </Badge>
            ) : null}
          </Group>
        </Group>
      }
    >
      <Stack gap="sm">
        {/* Toolbar */}
        <Paper withBorder radius="md" p="sm">
          <Group align="flex-end" wrap="wrap" justify="space-between">
            <Group gap="xs" wrap="wrap">
              <Text fw={700}>Fields</Text>
              <Badge variant="light" color="gray">
                {confirmedFields.length}
              </Badge>
              {suggestedFields.length ? (
                <Badge variant="light" color="grape">
                  {suggestedFields.length} suggested
                </Badge>
              ) : null}
              <Tooltip
                withArrow
                label="These are the fields you want the pipeline to extract for this mailbox-scoped intent."
              >
                <ActionIcon variant="subtle" aria-label="Info">
                  <IconInfoCircle size={18} />
                </ActionIcon>
              </Tooltip>
            </Group>

            <Group gap="xs" wrap="wrap">
              <Button
                variant="light"
                radius="md"
                leftSection={<IconPlus size={18} />}
                onClick={addField}
                disabled={!canEdit}
              >
                Add field
              </Button>

              <Button
                radius="md"
                leftSection={<IconDeviceFloppy size={18} />}
                onClick={saveFieldConfig}
                loading={savingFields}
                disabled={!canEdit || !hasUnsavedChanges}
              >
                Save
              </Button>
            </Group>
          </Group>

          <Divider my="sm" />

          {!canEdit ? (
            <Text size="sm" c="dimmed">
              No intent selected.
            </Text>
          ) : null}
        </Paper>

        {suggestedFields.length ? (
          <Paper withBorder radius="md" p="sm">
            <Group justify="space-between" align="center" mb="xs">
              <Text fw={700} size="sm">
                Suggested fields
              </Text>
              <Text size="xs" c="dimmed">
                Review and accept or reject.
              </Text>
            </Group>

            <Table withTableBorder withColumnBorders highlightOnHover>
              <Table.Thead>
                <Table.Tr>
                  <Table.Th style={{ width: 180 }}>Name</Table.Th>
                  <Table.Th style={{ width: 120 }}>Type</Table.Th>
                  <Table.Th>Description</Table.Th>
                  <Table.Th style={{ width: 160 }} />
                </Table.Tr>
              </Table.Thead>
              <Table.Tbody>
                {suggestedFields.map((field) => (
                  <Table.Tr key={field.ui_id}>
                    <Table.Td>
                      <Text size="sm" fw={600}>
                        {field.name}
                      </Text>
                    </Table.Td>
                    <Table.Td>
                      <Text size="sm">{field.type || "string"}</Text>
                    </Table.Td>
                    <Table.Td>
                      <Text size="sm" c="dimmed" lineClamp={2}>
                        {field.description || ""}
                      </Text>
                    </Table.Td>
                    <Table.Td>
                      <Group gap="xs" justify="flex-end">
                        <Button
                          size="xs"
                          variant="light"
                          color="teal"
                          onClick={() => acceptSuggestedField(field.ui_id)}
                        >
                          Accept
                        </Button>
                        <Button
                          size="xs"
                          variant="light"
                          color="red"
                          onClick={() => rejectSuggestedField(field.ui_id)}
                        >
                          Reject
                        </Button>
                      </Group>
                    </Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </Paper>
        ) : null}

        {/* Fields table */}
        <Paper withBorder radius="md" p="sm">
          {!canEdit ? (
            <Text size="sm" c="dimmed">
              Choose an intent first.
            </Text>
          ) : loadingFields ? (
            <Group justify="center" py="lg">
              <Loader size="sm" />
              <Text size="sm" c="dimmed">
                Loading fields…
              </Text>
            </Group>
          ) : confirmedFields.length === 0 ? (
            <Text size="sm" c="dimmed">
              No confirmed fields yet.
            </Text>
          ) : (
            <ScrollArea h="45vh" offsetScrollbars>
              <Table withTableBorder withColumnBorders highlightOnHover>
                <Table.Thead>
                  <Table.Tr>
                    <Table.Th style={{ width: 45 }} />
                    <Table.Th style={{ width: 170 }}>Name</Table.Th>
                    <Table.Th style={{ width: 100 }}>Type</Table.Th>
                    <Table.Th>Description</Table.Th>
                    <Table.Th style={{ width: 170 }}>Regex pattern</Table.Th>
                    <Table.Th style={{ width: 80 }}>Required</Table.Th>
                    <Table.Th style={{ width: 50 }} />
                  </Table.Tr>
                </Table.Thead>

                <Table.Tbody>
                  {confirmedFields.map((field) => {
                    return (
                      <Fragment key={field.ui_id}>
                        <Table.Tr>
                          <Table.Td>
                            <Tooltip
                              withArrow
                              label={field.expanded ? "Hide advanced" : "Show advanced"}
                            >
                              <ActionIcon
                                variant="subtle"
                                onClick={() => toggleExpandedById(field.ui_id)}
                                aria-label="Toggle advanced"
                              >
                                {field.expanded ? (
                                  <IconChevronDown size={18} />
                                ) : (
                                  <IconChevronRight size={18} />
                                )}
                              </ActionIcon>
                            </Tooltip>
                          </Table.Td>

                          <Table.Td>
                            <TextInput
                              value={field.name}
                              radius="md"
                              placeholder="e.g. order_id"
                              onChange={(e) =>
                                updateFieldById(field.ui_id, { name: e.currentTarget.value })
                              }
                              style={{ flex: 1 }}
                            />
                          </Table.Td>

                          <Table.Td>
                            <TextInput
                              value={field.type ?? ""}
                              radius="md"
                              placeholder="e.g. string"
                              onChange={(e) =>
                                updateFieldById(field.ui_id, { type: e.currentTarget.value })
                              }
                            />
                          </Table.Td>

                          <Table.Td>
                            <TextInput
                              value={field.description ?? ""}
                              radius="md"
                              placeholder="Short description (optional)"
                              onChange={(e) =>
                                updateFieldById(field.ui_id, {
                                  description: e.currentTarget.value,
                                })
                              }
                            />
                          </Table.Td>

                          <Table.Td>
                            <TextInput
                              value={field.pattern ?? ""}
                              radius="md"
                              placeholder="e.g. \\b3\\d{8}\\b"
                              onChange={(e) =>
                                updateFieldById(field.ui_id, { pattern: e.currentTarget.value })
                              }
                            />
                          </Table.Td>

                          <Table.Td align="center">
                            <Tooltip label={field.required ? "Required" : "Optional"} withArrow>
                              <Switch
                                checked={Boolean(field.required)}
                                onChange={(e) =>
                                  updateFieldById(field.ui_id, { required: e.currentTarget.checked })
                                }
                              />
                            </Tooltip>
                          </Table.Td>

                          <Table.Td align="center">
                            <Tooltip label="Remove field" withArrow>
                              <ActionIcon
                                variant="light"
                                color="red"
                                onClick={() => removeFieldById(field.ui_id)}
                                aria-label="Remove field"
                              >
                                <IconTrash size={18} />
                              </ActionIcon>
                            </Tooltip>
                          </Table.Td>
                        </Table.Tr>

                        <Table.Tr>
                          <Table.Td colSpan={7} style={{ paddingTop: 0 }}>
                            <Collapse in={Boolean(field.expanded)}>
                              <Paper withBorder radius="md" p="sm" mt="xs">
                                <Grid gutter="sm">
                                  <Grid.Col span={{ base: 12, md: 6 }}>
                                    <TextInput
                                      label="Hint"
                                      radius="md"
                                      placeholder="How should the LLM interpret this field?"
                                      value={field.hint ?? ""}
                                      onChange={(e) =>
                                        updateFieldById(field.ui_id, { hint: e.currentTarget.value })
                                      }
                                    />
                                  </Grid.Col>

                                  <Grid.Col span={{ base: 12, md: 6 }}>
                                    <TextInput
                                      label="Examples (comma-separated)"
                                      radius="md"
                                      placeholder="e.g. next Wednesday, this Friday"
                                      value={field.examples_text ?? ""}
                                      onChange={(e) =>
                                        updateFieldById(field.ui_id, {
                                          examples_text: e.currentTarget.value,
                                        })
                                      }
                                      onBlur={() => {
                                        const parsed = (field.examples_text ?? "")
                                          .split(",")
                                          .map((item) => item.trim())
                                          .filter(Boolean);

                                        updateFieldById(field.ui_id, {
                                          examples: parsed,
                                          examples_text: parsed.join(", "), // optional: normalize formatting on blur
                                        });
                                      }}
                                    />
                                  </Grid.Col>
                                </Grid>
                              </Paper>
                            </Collapse>
                          </Table.Td>
                        </Table.Tr>
                      </Fragment>
                    );
                  })}
                </Table.Tbody>
              </Table>
            </ScrollArea>
          )}
        </Paper>
      </Stack>
    </Modal>
  );
}
