import { Group, Paper, Stack, Text } from "@mantine/core";

type PageHeaderProps = {
  title: string;
  subtitle?: string;
  badges?: React.ReactNode;
};

export function PageHeader({
  title,
  subtitle,
  badges,
}: PageHeaderProps) {
  return (
    <Paper withBorder radius="md" p="sm">
      <Group justify="space-between" align="flex-start" wrap="wrap">
        <Stack gap={2} style={{ minWidth: 260 }}>
          <Text fw={800} size="lg">
            {title}
          </Text>
          {subtitle ? (
            <Text size="sm" c="dimmed">
              {subtitle}
            </Text>
          ) : null}
        </Stack>

        <Group gap="xs" wrap="wrap" style={{ flex: 1, justifyContent: "flex-end" }}>
          {badges ? (
            <Group gap="xs" wrap="wrap" justify="flex-end" style={{ width: "90%" }}>
              {badges}
            </Group>
          ) : null}
        </Group>
      </Group>
    </Paper>
  );
}
