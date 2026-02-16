import { Box, Divider, NavLink, Stack, Text, ThemeIcon } from "@mantine/core";
import {
  IconInbox,
  IconSettings,
  IconMailbox,
  IconSparkles,
  IconChartBar,
} from "@tabler/icons-react";
import { Link, useLocation } from "react-router";
import classes from "../assets/SideNav.module.css";

function isActive(pathname: string, to: string) {
  return pathname === to || pathname.startsWith(to + "/");
}

export function SideNav() {
  const location = useLocation();

  return (
    <Stack gap="sm" mt="md">
      <Box>
        <Text size="xs" fw={700} c="dimmed" tt="uppercase" className={classes.sectionTitle}>
          Operations
        </Text>

        <NavLink
          component={Link}
          to="/emails"
          label="Emails"
          leftSection={
            <ThemeIcon radius="md" size="md" variant="light" color="teal" className={classes.icon}>
              <IconInbox size={18} />
            </ThemeIcon>
          }
          active={isActive(location.pathname, "/emails")}
          variant="subtle"
          color="teal"
          classNames={{
            root: classes.link,
            body: classes.body,
            label: classes.label,
          }}
        />
      </Box>

      <Divider />

      <Box>
        <Text size="xs" fw={700} c="dimmed" tt="uppercase" className={classes.sectionTitle}>
          Configuration
        </Text>

        <NavLink
          component={Link}
          to="/subscriptions"
          label="Mailboxes & ingestion"
          leftSection={
            <ThemeIcon radius="md" size="md" variant="light" color="teal" className={classes.icon}>
              <IconMailbox size={18} />
            </ThemeIcon>
          }
          active={isActive(location.pathname, "/subscriptions")}
          variant="subtle"
          color="teal"
          classNames={{
            root: classes.link,
            body: classes.body,
            label: classes.label,
          }}
        />

        <NavLink
          component={Link}
          to="/intents"
          label="Intents & extraction"
          leftSection={
            <ThemeIcon radius="md" size="md" variant="light" color="teal" className={classes.icon}>
              <IconSparkles size={18} />
            </ThemeIcon>
          }
          active={isActive(location.pathname, "/intents")}
          variant="subtle"
          color="teal"
          classNames={{
            root: classes.link,
            body: classes.body,
            label: classes.label,
          }}
        />

        <NavLink
          component={Link}
          to="/settings"
          label="Settings"
          leftSection={
            <ThemeIcon radius="md" size="md" variant="light" color="teal" className={classes.icon}>
              <IconSettings size={18} />
            </ThemeIcon>
          }
          active={isActive(location.pathname, "/settings")}
          variant="subtle"
          color="teal"
          classNames={{
            root: classes.link,
            body: classes.body,
            label: classes.label,
          }}
        />
      </Box>

      <Divider />

      <Box>
        <Text size="xs" fw={700} c="dimmed" tt="uppercase" className={classes.sectionTitle}>
          Insights
        </Text>

        <NavLink
          component={Link}
          to="/stats"
          label="Stats"
          leftSection={
            <ThemeIcon radius="md" size="md" variant="light" color="teal" className={classes.icon}>
              <IconChartBar size={18} />
            </ThemeIcon>
          }
          active={isActive(location.pathname, "/stats")}
          variant="subtle"
          color="teal"
          classNames={{
            root: classes.link,
            body: classes.body,
            label: classes.label,
          }}
        />
      </Box>
    </Stack>
  );
}
