import { useEffect, useMemo, useState } from "react";
import {
  Modal,
  Stack,
  Text,
  Code,
  Loader,
  Badge,
  Group,
  Button,
  Select,
  Paper,
  ScrollArea,
  Table,
  Divider,
  Card,
  Grid,
  ActionIcon,
  Tooltip,
  CopyButton,
  SimpleGrid,
} from "@mantine/core";
import {
  IconCopy,
  IconRefresh,
  IconCheck,
  IconX,
  IconInfoCircle,
} from "@tabler/icons-react";
import type { EmailDetail, FeedbackSummary, IntentItem } from "../../lib/types";
import { emailsApi, intentsApi } from "../../api";

interface ViewEmailModalProps {
  opened: boolean;
  onClose: () => void;
  onEmailUpdated: (email: EmailDetail) => void;
  email: EmailDetail | null;
  loading: boolean;
}

export function ViewEmailModal({
  opened,
  onClose,
  onEmailUpdated,
  email,
  loading,
}: ViewEmailModalProps) {
  const [savingFeedback, setSavingFeedback] = useState(false);
  const [feedbackSaved, setFeedbackSaved] = useState(false);
  const [rerunning, setRerunning] = useState(false);
  const [showIncorrect, setShowIncorrect] = useState(false);
  const [intents, setIntents] = useState<IntentItem[]>([]);
  const [correctIntent, setCorrectIntent] = useState<string | null>(null);
  const [latestFeedback, setLatestFeedback] = useState<FeedbackSummary | null>(
    null
  );

  const canMarkCorrect = Boolean(
    email?.id &&
    email?.extraction?.intent &&
    email?.extraction?.intent !== "unknown"
  );
  const canSubmitIncorrect = Boolean(email?.id && correctIntent);

  useEffect(() => {
    if (!opened) return;
    intentsApi.list().then(setIntents).catch(() => setIntents([]));
  }, [opened]);

  useEffect(() => {
    setLatestFeedback(email?.feedback ?? null);
    setFeedbackSaved(false);
  }, [email?.feedback, email?.id]);

  useEffect(() => {
    if (!showIncorrect) setCorrectIntent(null);
  }, [showIncorrect]);

  const intentOptions = useMemo(
    () => intents.map((intent) => ({ value: intent.name, label: intent.name })),
    [intents]
  );

  const extractedEntries = useMemo(() => {
    const fields = email?.extraction?.fields ?? {};
    return Object.entries(fields).sort(([a], [b]) => a.localeCompare(b));
  }, [email?.extraction?.fields]);

  // --- Configured schema (what was supposed to be recognized) comes from extraction.config
  const configuredFieldNames = useMemo(() => {
    const cfg = email?.extraction?.config;
    // Only treat intent-specific config as "configured fields"
    if (!cfg || cfg.source !== "intent") return [];
    return cfg.field_names ?? [];
  }, [email?.extraction?.config]);

  const extractedKeys = useMemo(
    () => extractedEntries.map(([k]) => k),
    [extractedEntries]
  );

  const missingConfigured = useMemo(() => {
    const got = new Set(extractedKeys);
    return configuredFieldNames.filter((k) => !got.has(k));
  }, [configuredFieldNames, extractedKeys]);

  const unexpectedExtracted = useMemo(() => {
    const expected = new Set(configuredFieldNames);
    return extractedKeys.filter((k) => !expected.has(k));
  }, [configuredFieldNames, extractedKeys]);

  function renderFieldValue(value: unknown) {
    if (value === null || value === undefined || value === "") {
      return (
        <Text size="sm" c="dimmed">
          –
        </Text>
      );
    }
    if (
      typeof value === "string" ||
      typeof value === "number" ||
      typeof value === "boolean"
    ) {
      return <Text size="sm">{String(value)}</Text>;
    }
    return <Code>{JSON.stringify(value)}</Code>;
  }

  async function markCorrect() {
    if (!email?.id || !email.extraction?.intent) return;

    setSavingFeedback(true);
    try {
      await emailsApi.submitFeedback(email.id, {
        is_correct: true,
        correct_intent: email.extraction.intent,
        corrected_fields: email.extraction.fields ?? {},
      });

      const refreshed = await emailsApi.getById(email.id);
      onEmailUpdated(refreshed);
      setLatestFeedback(refreshed.feedback ?? null);

      setFeedbackSaved(true);
      setShowIncorrect(false);
    } finally {
      setSavingFeedback(false);
    }
  }

  async function markIncorrect() {
    if (!email?.id) return;

    setSavingFeedback(true);
    try {
      await emailsApi.submitFeedback(email.id, {
        is_correct: false,
        correct_intent: correctIntent ?? "",
        corrected_fields: email?.extraction?.fields ?? {},
      });

      const refreshed = await emailsApi.getById(email.id);
      onEmailUpdated(refreshed);
      setLatestFeedback(refreshed.feedback ?? null);

      setFeedbackSaved(true);
      setShowIncorrect(false);
    } finally {
      setSavingFeedback(false);
    }
  }

  async function rerunExtraction() {
    if (!email?.id) return;
    setRerunning(true);
    try {
      const updated = await emailsApi.rerunExtraction(email.id);
      onEmailUpdated(updated);
    } finally {
      setRerunning(false);
    }
  }

  const reviewBadge = latestFeedback ? (
    <Badge
      variant="light"
      color={latestFeedback.is_correct ? "green" : "red"}
      leftSection={
        latestFeedback.is_correct ? (
          <IconCheck size={18} />
        ) : (
          <IconX size={18} />
        )
      }
    >
      {latestFeedback.is_correct
        ? "Reviewed: correct"
        : `Reviewed: incorrect → ${latestFeedback.correct_intent}`}
    </Badge>
  ) : (
    <Badge variant="outline" c="dimmed">
      Not reviewed
    </Badge>
  );

  const extraction = email?.extraction;

  const configuredFieldCount = configuredFieldNames.length;

  return (
    <Modal
      opened={opened}
      onClose={onClose}
      size="80%"
      radius="md"
      padding="md"
      overlayProps={{ backgroundOpacity: 0.55, blur: 4 }}
      withCloseButton
      title={
        <Group justify="space-between" align="flex-start" wrap="nowrap">
          <Stack gap={4} style={{ minWidth: 0 }}>
            <Group>
              <Text fw={800} size="lg" lineClamp={2}>
                {email?.subject || "(no subject)"}
              </Text>
              {email?.id ? (
                <CopyButton value={email.id}>
                  {({ copied, copy }) => (
                    <Tooltip label={copied ? "Copied" : "Copy email id"}>
                      <ActionIcon
                        variant="subtle"
                        onClick={copy}
                        aria-label="Copy email id"
                      >
                        <IconCopy size={18} />
                      </ActionIcon>
                    </Tooltip>
                  )}
                </CopyButton>
              ) : null}
            </Group>
            <Group gap="xs" wrap="wrap">
              <Text size="xs" c="dimmed">
                {email?.created_at
                  ? new Date(email.created_at).toLocaleString()
                  : ""}
              </Text>
              <Text size="xs" c="dimmed">
                •
              </Text>
              <Text size="xs" c="dimmed" lineClamp={1}>
                {email?.from_email || ""}
              </Text>
            </Group>
          </Stack>
        </Group>
      }
    >
      {loading ? (
        <Group justify="center" py="xl">
          <Loader />
        </Group>
      ) : !email ? (
        <Text c="dimmed">No data</Text>
      ) : (
        <Stack gap="md">
          {/* Intent & extraction */}
          <Card withBorder radius="lg" p="md">
            <Group justify="space-between" align="center" mb="xs">
              <Group gap="xs">
                <Text fw={700}>Intent & extraction</Text>
                <Tooltip
                  label="Model prediction + extracted fields. Review it below and mark correct/incorrect."
                  withArrow
                >
                  <ActionIcon size="sm" variant="subtle" aria-label="Info">
                    <IconInfoCircle size={18} />
                  </ActionIcon>
                </Tooltip>

                <Tooltip label="Re-run extraction">
                  <ActionIcon
                    variant="subtle"
                    onClick={rerunExtraction}
                    disabled={!email?.id || rerunning}
                    aria-label="Re-run extraction"
                  >
                    <IconRefresh size={18} />
                  </ActionIcon>
                </Tooltip>
              </Group>

              {feedbackSaved ? (
                <Badge variant="light" color="gray">
                  Saved
                </Badge>
              ) : null}
            </Group>

            {!extraction ? (
              <Text size="sm" c="dimmed">
                No extraction data yet.
              </Text>
            ) : (
              <Grid gutter="md">
                {/* Left: prediction + review */}
                <Grid.Col span={{ base: 12, md: 5 }}>
                  <Stack gap="sm">
                    {/* Prediction summary */}
                    <Paper withBorder radius="md" p="sm">
                      <Stack gap={6}>
                        <Group
                          justify="space-between"
                          align="baseline"
                          wrap="nowrap"
                        >
                          <Text size="xs" c="dimmed">
                            Predicted intent
                          </Text>
                          <Badge variant="light">{extraction.intent}</Badge>
                        </Group>

                        <SimpleGrid cols={2} spacing="xs" verticalSpacing="xs">
                          <Stack gap={2}>
                            <Text size="xs" c="dimmed">
                              Confidence
                            </Text>
                            <Text fw={600} size="sm">
                              {extraction.confidence}%
                            </Text>
                          </Stack>

                          <Stack gap={2}>
                            <Text size="xs" c="dimmed">
                              Tokens (approx.)
                            </Text>
                            <Text fw={600} size="sm">
                              {extraction.total_tokens || 0}
                            </Text>
                          </Stack>

                          <Stack gap={2}>
                            <Text size="xs" c="dimmed">
                              Configured fields
                            </Text>
                            <Text fw={600} size="sm">
                              {configuredFieldCount}
                            </Text>
                          </Stack>
                        </SimpleGrid>

                        {configuredFieldNames.length ? (
                          <Text size="xs" c="dimmed" lineClamp={2}>
                            {configuredFieldNames.join(", ")}
                          </Text>
                        ) : (
                          <Text size="xs" c="dimmed">
                            No configured fields for this email.
                          </Text>
                        )}
                      </Stack>
                    </Paper>

                    {/* Review / feedback */}
                    <Paper withBorder radius="md" p="sm">
                      <Stack gap="xs">
                        <Group justify="space-between" align="center">
                          <Text fw={600} size="sm">
                            Review
                          </Text>
                          {reviewBadge}
                        </Group>

                        <Group gap="xs" wrap="wrap">
                          <Button
                            size="xs"
                            color="green"
                            variant="light"
                            leftSection={<IconCheck size={18} />}
                            onClick={markCorrect}
                            loading={savingFeedback}
                            disabled={!canMarkCorrect}
                            radius="md"
                          >
                            Mark correct
                          </Button>

                          <Button
                            size="xs"
                            variant={showIncorrect ? "filled" : "light"}
                            color="red"
                            leftSection={<IconX size={18} />}
                            onClick={() =>
                              setShowIncorrect((prev) => !prev)
                            }
                            disabled={savingFeedback}
                            radius="md"
                          >
                            Mark incorrect
                          </Button>
                        </Group>

                        {showIncorrect ? (
                          <>
                            <Divider />
                            <Select
                              label="Correct intent"
                              description="Select what the intent should have been."
                              placeholder="Select intent"
                              data={intentOptions}
                              value={correctIntent}
                              onChange={setCorrectIntent}
                              nothingFoundMessage="No intents found"
                            />
                            <Button
                              size="xs"
                              onClick={markIncorrect}
                              loading={savingFeedback}
                              disabled={!canSubmitIncorrect}
                              radius="md"
                            >
                              Save correction
                            </Button>
                          </>
                        ) : null}
                      </Stack>
                    </Paper>
                  </Stack>
                </Grid.Col>

                {/* Right: extracted fields */}
                <Grid.Col span={{ base: 12, md: 7 }}>
                  <Paper withBorder radius="md" p="sm">
                    <Group justify="space-between" align="center" mb="xs">
                      <Stack gap={2}>
                        <Text fw={600} size="sm">
                          Extracted values
                        </Text>
                        {configuredFieldNames.length ? (
                          <Text size="xs" c="dimmed">
                            {missingConfigured.length
                              ? `Missing ${missingConfigured.length} configured field(s)`
                              : "All configured fields present"}
                            {unexpectedExtracted.length
                              ? ` • ${unexpectedExtracted.length} unexpected`
                              : ""}
                          </Text>
                        ) : (
                          <Text size="xs" c="dimmed">
                            No configured schema — showing everything extracted.
                          </Text>
                        )}
                      </Stack>

                      <Badge variant="light" color="gray">
                        {extractedEntries.length}
                      </Badge>
                    </Group>

                    <ScrollArea h={200} type="auto">
                      {extractedEntries.length === 0 ? (
                        <Text size="sm" c="dimmed" py="xs">
                          No extracted fields.
                        </Text>
                      ) : (
                        <Table
                          striped
                          highlightOnHover
                          verticalSpacing="xs"
                          horizontalSpacing="md"
                          withColumnBorders={false}
                        >
                          <Table.Thead>
                            <Table.Tr>
                              <Table.Th style={{ width: 180 }}>Field</Table.Th>
                              <Table.Th>Value</Table.Th>
                            </Table.Tr>
                          </Table.Thead>
                          <Table.Tbody>
                            {extractedEntries.map(([key, value]) => (
                              <Table.Tr key={key}>
                                <Table.Td>
                                  <Text size="sm" fw={600}>
                                    {key}
                                  </Text>
                                </Table.Td>
                                <Table.Td>{renderFieldValue(value)}</Table.Td>
                              </Table.Tr>
                            ))}
                          </Table.Tbody>
                        </Table>
                      )}
                    </ScrollArea>
                  </Paper>
                </Grid.Col>
              </Grid>
            )}
          </Card>

          {/* Bodies */}
          <Grid gutter="md">
            <Grid.Col span={{ base: 12, md: 6 }}>
              <Card withBorder radius="lg" p="md">
                <Text fw={700} mb="xs">
                  Body (raw)
                </Text>
                <ScrollArea h={120} type="auto">
                  <Code block>{email.body_raw || "(empty)"}</Code>
                </ScrollArea>
              </Card>
            </Grid.Col>

            <Grid.Col span={{ base: 12, md: 6 }}>
              <Card withBorder radius="lg" p="md">
                <Text fw={700} mb="xs">
                  Body (sent to LLM)
                </Text>
                <ScrollArea h={120} type="auto">
                  <Code block>{email.body_normalized || "(empty)"}</Code>
                </ScrollArea>
              </Card>
            </Grid.Col>
          </Grid>
        </Stack>
      )}
    </Modal>
  );
}
