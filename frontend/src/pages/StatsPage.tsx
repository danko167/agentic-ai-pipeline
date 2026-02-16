import { useCallback, useEffect, useMemo, useState, Fragment } from "react";
import {
  ActionIcon,
  Badge,
  Center,
  Collapse,
  Grid,
  Group,
  Loader,
  Paper,
  ScrollArea,
  Stack,
  Table,
  Text,
  ThemeIcon,
} from "@mantine/core";
import {
  IconChevronDown,
  IconChevronRight,
  IconExternalLink,
  IconHash,
  IconMailbox,
  IconMail,
  IconSparkles,
} from "@tabler/icons-react";
import { statsApi } from "../api";
import type { StatsResponse } from "../lib/types";
import { PageHeader } from "../components/PageHeader";
import { GLOBAL_REFRESH_EVENT } from "../App";

type IntentMailboxRow = { intent: string; mailbox: string; count: number };

function groupByIntent(rows: IntentMailboxRow[]) {
  const map = new Map<
    string,
    { intent: string; byMailbox: { mailbox: string; count: number }[]; total: number }
  >();

  for (const r of rows) {
    const cur = map.get(r.intent) ?? { intent: r.intent, byMailbox: [], total: 0 };
    cur.byMailbox.push({ mailbox: r.mailbox, count: r.count });
    cur.total += r.count;
    map.set(r.intent, cur);
  }

  for (const v of map.values()) {
    v.byMailbox.sort((a, b) => b.count - a.count);
  }

  return Array.from(map.values()).sort((a, b) => b.total - a.total);
}

export function StatsPage() {
  const [loadingStats, setLoadingStats] = useState(false);
  const [stats, setStats] = useState<StatsResponse | null>(null);

  const [expandedConfirmed, setExpandedConfirmed] = useState<Set<string>>(new Set());
  const [expandedObserved, setExpandedObserved] = useState<Set<string>>(new Set());

  const loadStats = useCallback(async () => {
    setLoadingStats(true);
    try {
      const data = await statsApi.get();
      setStats(data);
    } finally {
      setLoadingStats(false);
    }
  }, []);

  useEffect(() => {
    void loadStats();
  }, [loadStats]);

  useEffect(() => {
    const handler = () => void loadStats();
    window.addEventListener(GLOBAL_REFRESH_EVENT, handler);
    return () => window.removeEventListener(GLOBAL_REFRESH_EVENT, handler);
  }, [loadStats]);

  const overview = stats?.overview;

  const emailsPerMailboxRows = useMemo(() => {
    const rows = stats?.emails_per_mailbox ?? [];
    if (!rows.length) return null;

    const tokenByMailbox = new Map((stats?.tokens_per_mailbox ?? []).map((r) => [r.mailbox, r]));

    return rows.map((row) => {
      const t = tokenByMailbox.get(row.mailbox);

      return (
        <Table.Tr key={row.mailbox}>
          <Table.Td>
            <Group gap={8} wrap="nowrap">
              <IconMailbox size={18} />
              <Text size="sm" fw={600} lineClamp={1}>
                {row.mailbox}
              </Text>
            </Group>
          </Table.Td>

          <Table.Td>
            <Badge variant="light" color="teal" leftSection={<IconMail size={18} />}>
              {row.count}
            </Badge>
          </Table.Td>

          <Table.Td>
            {t ? (
              <Badge variant="light" color="teal" leftSection={<IconHash size={18} />}>
                {t.total_tokens}
              </Badge>
            ) : (
              <Text size="sm" c="dimmed">
                —
              </Text>
            )}
          </Table.Td>

          <Table.Td>
            {t ? (
              <Badge variant="light" color="teal">
                {t.avg_tokens.toFixed(1)}
              </Badge>
            ) : (
              <Text size="sm" c="dimmed">
                —
              </Text>
            )}
          </Table.Td>
        </Table.Tr>
      );
    });
  }, [stats]);

  const confirmedByIntent = useMemo(() => {
    const rows = (stats?.intents_per_mailbox_confirmed ?? []) as IntentMailboxRow[];
    return rows.length ? groupByIntent(rows) : [];
  }, [stats]);

  const observedByIntent = useMemo(() => {
    const rows = (stats?.intents_per_mailbox_observed ?? []) as IntentMailboxRow[];
    return rows.length ? groupByIntent(rows) : [];
  }, [stats]);

  const toggleExpanded = (which: "confirmed" | "observed", intent: string) => {
    if (which === "confirmed") {
      setExpandedConfirmed((prev) => {
        const next = new Set(prev);
        if (next.has(intent)) {
          next.delete(intent);
        } else {
          next.add(intent);
        }
        return next;
      });
    } else {
      setExpandedObserved((prev) => {
        const next = new Set(prev);
        if (next.has(intent)) {
          next.delete(intent);
        } else {
          next.add(intent);
        }
        return next;
      });
    }
  };

  const renderIntentTable = (
    which: "confirmed" | "observed",
    title: string,
    iconColor: "purple" | "gray",
    totalBadgeColor: "teal" | "yellow",
    data: { intent: string; total: number; byMailbox: { mailbox: string; count: number }[] }[],
    expandedSet: Set<string>,
    emptyText: string
  ) => {
    return (
      <Paper withBorder radius="md" p="sm" h="100%">
        <Group justify="space-between" mb="xs" wrap="wrap">
          <Group gap="xs">
            <IconSparkles size={18} color={iconColor} />
            <Text fw={700}>{title}</Text>
          </Group>
        </Group>

        {loadingStats ? (
          <Center py="md">
            <Loader color="teal" size="sm" />
          </Center>
        ) : data.length ? (
          <ScrollArea h={240} offsetScrollbars>
            <Table withTableBorder striped highlightOnHover>
              <Table.Thead>
                <Table.Tr>
                  <Table.Th>Intent</Table.Th>
                  <Table.Th style={{ width: 160 }}>Total emails</Table.Th>
                </Table.Tr>
              </Table.Thead>

              <Table.Tbody>
                {data.map((row) => {
                  const opened = expandedSet.has(row.intent);
                  const Chevron = opened ? IconChevronDown : IconChevronRight;

                  return (
                    <Fragment key={`${which}-${row.intent}`}>
                      <Table.Tr>
                        <Table.Td>
                          <Group gap={8} wrap="nowrap" style={{ minWidth: 0 }}>
                            <ActionIcon
                              variant="subtle"
                              color="gray"
                              onClick={() => toggleExpanded(which, row.intent)}
                              aria-label={opened ? "Collapse mailbox breakdown" : "Expand mailbox breakdown"}
                            >
                              <Chevron size={18} />
                            </ActionIcon>

                            <Text size="sm" fw={600} lineClamp={1} style={{ flex: 1 }}>
                              {row.intent}
                            </Text>
                          </Group>
                        </Table.Td>

                        <Table.Td>
                          <Badge
                            variant="light"
                            color={totalBadgeColor}
                            leftSection={<IconMail size={18} />}
                          >
                            {row.total}
                          </Badge>
                        </Table.Td>
                      </Table.Tr>

                      <Table.Tr>
                        <Table.Td colSpan={2} style={{ paddingTop: 0 }}>
                          <Collapse in={opened}>
                            <Paper withBorder radius="md" p="xs" mt="xs">
                              <Group gap="xs" wrap="wrap">
                                {row.byMailbox.map((m) => (
                                  <Badge
                                    key={`${which}-${row.intent}-${m.mailbox}`}
                                    variant="light"
                                    color="gray"
                                    leftSection={<IconMailbox size={14} />}
                                  >
                                    {m.mailbox}: {m.count}
                                  </Badge>
                                ))}
                              </Group>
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
        ) : (
          <Text c="dimmed" size="sm">
            {emptyText}
          </Text>
        )}
      </Paper>
    );
  };

  return (
    <Stack gap="sm">
      <PageHeader
        title="Stats"
        subtitle="High-level system counters and distributions."
        badges={
          loadingStats ? (
            <Loader size="sm" color="teal" />
          ) : overview ? (
            <Grid gutter="xs" style={{ width: "100%" }}>
              <Grid.Col span={{ base: 12, sm: 6, md: 3 }}>
                <Paper withBorder radius="md" p="xs" bg="blue.0">
                  <Group gap="xs" wrap="nowrap">
                    <ThemeIcon radius="md" variant="light" color="blue">
                      <IconMailbox size={16} />
                    </ThemeIcon>
                    <Stack gap={0}>
                      <Text size="xs" c="dimmed">
                        Mailboxes
                      </Text>
                      <Text fw={700} size="sm">
                        {overview.mailboxes}
                      </Text>
                    </Stack>
                  </Group>
                </Paper>
              </Grid.Col>

              <Grid.Col span={{ base: 12, sm: 6, md: 3 }}>
                <Paper withBorder radius="md" p="xs" bg="grape.0">
                  <Group gap="xs" wrap="nowrap">
                    <ThemeIcon radius="md" variant="light" color="grape">
                      <IconExternalLink size={16} />
                    </ThemeIcon>
                    <Stack gap={0}>
                      <Text size="xs" c="dimmed">
                        Subscriptions
                      </Text>
                      <Text fw={700} size="sm">
                        {overview.subscriptions}
                      </Text>
                    </Stack>
                  </Group>
                </Paper>
              </Grid.Col>

              <Grid.Col span={{ base: 12, sm: 6, md: 3 }}>
                <Paper withBorder radius="md" p="xs" bg="teal.0">
                  <Group gap="xs" wrap="nowrap">
                    <ThemeIcon radius="md" variant="light" color="teal">
                      <IconMail size={16} />
                    </ThemeIcon>
                    <Stack gap={0}>
                      <Text size="xs" c="dimmed">
                        Emails
                      </Text>
                      <Text fw={700} size="sm">
                        {overview.emails}
                      </Text>
                    </Stack>
                  </Group>
                </Paper>
              </Grid.Col>

              <Grid.Col span={{ base: 12, sm: 6, md: 3 }}>
                <Paper withBorder radius="md" p="xs" bg="orange.0">
                  <Group gap="xs" wrap="nowrap">
                    <ThemeIcon radius="md" variant="light" color="orange">
                      <IconHash size={16} />
                    </ThemeIcon>
                    <Stack gap={0}>
                      <Text size="xs" c="dimmed">
                        Tokens
                      </Text>
                      <Text fw={700} size="sm">
                        {overview.total_tokens}
                      </Text>
                    </Stack>
                  </Group>
                </Paper>
              </Grid.Col>
            </Grid>
          ) : null
        }
      />

      <Grid gutter="sm" align="stretch">
        {/* Row 1: Mailbox totals full width */}
        <Grid.Col span={{ base: 12 }}>
          <Paper withBorder radius="md" p="sm" h="100%">
            <Group justify="space-between" mb="xs" wrap="wrap">
              <Group gap="xs">
                <IconMailbox size={18} />
                <Text fw={700}>Mailbox totals</Text>
              </Group>
            </Group>

            {loadingStats ? (
              <Center py="md">
                <Loader color="teal" size="sm" />
              </Center>
            ) : emailsPerMailboxRows ? (
              <ScrollArea h={150} offsetScrollbars>
                <Table withTableBorder striped highlightOnHover>
                  <Table.Thead>
                    <Table.Tr>
                      <Table.Th>Mailbox</Table.Th>
                      <Table.Th>Emails</Table.Th>
                      <Table.Th>Tokens</Table.Th>
                      <Table.Th>Avg/email</Table.Th>
                    </Table.Tr>
                  </Table.Thead>
                  <Table.Tbody>{emailsPerMailboxRows}</Table.Tbody>
                </Table>
              </ScrollArea>
            ) : (
              <Text c="dimmed" size="sm">
                No mailbox totals yet.
              </Text>
            )}
          </Paper>
        </Grid.Col>

        {/* Row 2: Confirmed + Observed in two columns */}
        <Grid.Col span={{ base: 12, md: 6 }}>
          {renderIntentTable(
            "confirmed",
            "Confirmed intents",
            "purple",
            "teal",
            confirmedByIntent,
            expandedConfirmed,
            "No confirmed intents yet."
          )}
        </Grid.Col>

        <Grid.Col span={{ base: 12, md: 6 }}>
          {renderIntentTable(
            "observed",
            "Observed intents",
            "gray",
            "yellow",
            observedByIntent,
            expandedObserved,
            "No observed intents yet."
          )}
        </Grid.Col>
      </Grid>
    </Stack>
  );
}
