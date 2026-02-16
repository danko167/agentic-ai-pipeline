import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Badge,
  Group,
  Loader,
  Table,
  Text,
  Stack,
  Divider,
  Paper,
  Grid,
  ScrollArea,
  ActionIcon,
  Pagination,
  Tooltip,
} from "@mantine/core";
import {
  IconEye,
  IconCheck,
  IconX,
  IconSparkles,
  IconPercentage,
  IconHash,
  IconClock,
} from "@tabler/icons-react";
import { emailsApi, intentsApi } from "../api";
import type { EmailListItem, EmailDetail, IntentItem } from "../lib/types";
import { ViewEmailModal } from "../components/modals/ViewEmailModal";
import { PageHeader } from "../components/PageHeader";
import { GLOBAL_REFRESH_EVENT } from "../App";


function confidenceColor(conf?: number) {
  const v = Number(conf ?? 0);
  if (v >= 85) return "green";
  if (v >= 70) return "teal";
  if (v >= 50) return "yellow";
  return "red";
}

function normalizeIntent(value: string) {
  return value.trim().toLowerCase().replace(/\s+/g, "_");
}

// ✅ NEW: confirmed key builder
function intentKey(mailbox: string | undefined | null, intentName: string) {
  return `${(mailbox ?? "").trim().toLowerCase()}::${normalizeIntent(intentName)}`;
}

export function EmailsPage() {
  const [loading, setLoading] = useState(false);
  const [items, setItems] = useState<EmailListItem[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [page, setPage] = useState(1);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<EmailDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [confirmedIntents, setConfirmedIntents] = useState<Set<string>>(new Set());

  const pageSize = 10;

  async function openEmail(id: string) {
    setSelectedId(id);
    setDetail(null);
    setDetailLoading(true);
    try {
      const data = await emailsApi.getById(id);
      setDetail(data);
    } finally {
      setDetailLoading(false);
    }
  }

  async function refreshConfirmedIntents() {
    const intents = await intentsApi.list();
    setConfirmedIntents(
      new Set(intents.map((intent: IntentItem) => intentKey(intent.mailbox, intent.name)))
    );
  }

  function handleEmailUpdated(updated: EmailDetail) {
    setDetail(updated);
    setItems((prev) =>
      prev.map((item) =>
        item.id === updated.id
          ? {
            ...item,
            extraction: updated.extraction ?? item.extraction,
            feedback: updated.feedback ?? item.feedback,
          }
          : item
      )
    );
    void refreshConfirmedIntents();
  }

  const load = useCallback(
    async (targetPage = page) => {
      setLoading(true);
      try {
        const [data, intents] = await Promise.all([
          emailsApi.list(targetPage, pageSize),
          intentsApi.list(),
        ]);

        setItems(data.items);
        setTotalCount(data.total);

        // mailbox-aware confirmed set
        setConfirmedIntents(
          new Set(
            intents.map((intent: IntentItem) => intentKey(intent.mailbox, intent.name))
          )
        );
      } finally {
        setLoading(false);
      }
    },
    [page, pageSize]
  );

  useEffect(() => {
    const handler = () => void load(page);
    window.addEventListener(GLOBAL_REFRESH_EVENT, handler);
    return () => window.removeEventListener(GLOBAL_REFRESH_EVENT, handler);
  }, [load, page]);

  useEffect(() => {
    void load(page);
  }, [page, load]);

  const emailRows = useMemo(
    () =>
      items.map((e) => {
        const conf = e.extraction?.confidence;
        const tokens = e.extraction?.total_tokens;
        const intentLabel = e.extraction?.intent || "";
        const intentNormalized = normalizeIntent(intentLabel);

        // include mailbox in lookup
        const isConfirmed =
          intentNormalized && e.mailbox
            ? confirmedIntents.has(intentKey(e.mailbox, intentLabel))
            : false;

        return (
          <Table.Tr key={e.id}>
            <Table.Td>
              <Text size="sm" lineClamp={1}>
                {e.from_email}
              </Text>
            </Table.Td>

            <Table.Td>
              <Text size="sm" fw={600} lineClamp={1}>
                {e.subject || "(no subject)"}
              </Text>
            </Table.Td>

            <Table.Td>
              <Group gap={6} wrap="nowrap">
                <IconSparkles size={18} />
                <Text size="sm" lineClamp={1}>
                  {intentLabel || "-"}
                </Text>
              </Group>
              {intentLabel && intentLabel !== "unknown" && !isConfirmed ? (
                <Badge variant="light" color="yellow" size="xs">
                  Unconfirmed
                </Badge>
              ) : null}
            </Table.Td>

            <Table.Td>
              {e.feedback ? (
                <Badge
                  variant="light"
                  color={e.feedback.is_correct ? "green" : "red"}
                  leftSection={e.feedback.is_correct ? <IconCheck size={18} /> : <IconX size={18} />}
                >
                  {e.feedback.is_correct ? "Correct" : `Incorrect (${e.feedback.correct_intent})`}
                </Badge>
              ) : e.extraction ? (
                <Badge variant="light" color="yellow" leftSection={<IconClock size={18} />}>
                  Pending review
                </Badge>
              ) : (
                <Text size="sm" c="dimmed">
                  Not processed
                </Text>
              )}
            </Table.Td>

            <Table.Td>
              {e.extraction ? (
                <Badge
                  variant="light"
                  color={confidenceColor(conf)}
                  leftSection={<IconPercentage size={18} />}
                >
                  {conf}%
                </Badge>
              ) : (
                <Text size="sm" c="dimmed">
                  -
                </Text>
              )}
            </Table.Td>

            <Table.Td>
              {e.extraction ? (
                <Badge variant="light" color="gray" leftSection={<IconHash size={18} />}>
                  {tokens ?? 0}
                </Badge>
              ) : (
                <Text size="sm" c="dimmed">
                  -
                </Text>
              )}
            </Table.Td>

            <Table.Td>
              <Group gap={6} wrap="nowrap">
                <IconClock size={18} />
                <Text size="xs">
                  {e.received_at ? new Date(e.received_at).toLocaleString() : "-"}
                </Text>
              </Group>
            </Table.Td>

            <Table.Td align="center">
              <Tooltip label="View email" withArrow>
                <ActionIcon
                  radius="md"
                  color="grape"
                  variant="outline"
                  onClick={() => openEmail(e.id)}
                  aria-label="View email"
                >
                  <IconEye size={18} />
                </ActionIcon>
              </Tooltip>
            </Table.Td>
          </Table.Tr>
        );
      }),
    [items, confirmedIntents] // include confirmedIntents dependency
  );

  const stats = useMemo(() => {
    return {
      total: totalCount,
      withExtraction: items.filter((i) => i.extraction).length,
      withFeedback: items.filter((i) => i.feedback).length,
    };
  }, [items, totalCount]);

  const totalPages = Math.max(1, Math.ceil(totalCount / pageSize));

  return (
    <Stack gap="sm">
      <Grid gutter="sm">
        <Grid.Col span={{ base: 12 }}>
          <PageHeader
            title="Emails"
            subtitle="Review ingested emails and mark intent correctness."
            badges={
              <>
                <Badge variant="light">{stats.total} emails</Badge>
                <Badge variant="light" color="teal">
                  {stats.withExtraction} extracted
                </Badge>
                <Badge variant="light" color="grape">
                  {stats.withFeedback} reviewed
                </Badge>
              </>
            }
          />

          <Paper withBorder radius="md" p="sm" mt="sm">
            <Group justify="space-between" mb="xs" wrap="wrap">
              <Text fw={700}>Recent emails</Text>
              <Badge variant="light" color="teal">
                Page {page} of {totalPages}
              </Badge>
            </Group>

            <Divider my="sm" />

            {loading ? (
              <Group justify="center" py="xl">
                <Loader />
              </Group>
            ) : items.length === 0 ? (
              <Text c="dimmed">No emails yet.</Text>
            ) : (
              <ScrollArea h={380} offsetScrollbars>
                <Table striped highlightOnHover withTableBorder withColumnBorders>
                  <Table.Thead>
                    <Table.Tr>
                      <Table.Th>From</Table.Th>
                      <Table.Th>Subject</Table.Th>
                      <Table.Th>Intent</Table.Th>
                      <Table.Th>Marked</Table.Th>
                      <Table.Th>Confidence</Table.Th>
                      <Table.Th>Tokens</Table.Th>
                      <Table.Th>Received</Table.Th>
                      <Table.Th />
                    </Table.Tr>
                  </Table.Thead>
                  <Table.Tbody>{emailRows}</Table.Tbody>
                </Table>
              </ScrollArea>
            )}

            <Group justify="center" mt="md">
              <Pagination
                size="sm"
                radius="md"
                color="teal"
                value={page}
                onChange={setPage}
                total={totalPages}
                withEdges
              />
            </Group>
          </Paper>
        </Grid.Col>
      </Grid>

      <ViewEmailModal
        opened={!!selectedId}
        onClose={() => setSelectedId(null)}
        onEmailUpdated={handleEmailUpdated}
        email={detail}
        loading={detailLoading}
      />
    </Stack>
  );
}
