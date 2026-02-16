import { AppShell, ActionIcon, Box, Group, Text, Tooltip } from "@mantine/core";
import { IconRefresh, IconTimelineEventText } from "@tabler/icons-react";
import { BrowserRouter, Link, Navigate, Outlet, Route, Routes } from "react-router";
import { SideNav } from "./components/SideNav";
import { EmailsPage } from "./pages/EmailsPage";
import { SubscriptionsPage } from "./pages/SubscriptionsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { StatsPage } from "./pages/StatsPage";
import { IntentsPage } from "./pages/IntentsPage";
import classes from "./assets/Components.module.css";

export const GLOBAL_REFRESH_EVENT = "aap:global-refresh";

function AppHeader() {
  return (
    <Box
      bg="white"
      style={{
        height: "100%",
        borderBottom: "1px solid var(--mantine-color-gray-2)",
      }}
    >
      <Group h="100%" px="md" justify="space-between">
        <Box
          component={Link}
          to="/emails"
          style={{ textDecoration: "none", color: "inherit" }}
        >
          <Group gap="sm" wrap="nowrap" className={classes.brand}>
            <Box className={classes.iconBox}>
              <IconTimelineEventText size={20} color="white" />
            </Box>

            <Box style={{ lineHeight: 1.1 }}>
              <Text fw={800}>Agentic AI Pipeline</Text>
              <Text size="xs" c="dimmed">
                Observe → calibrate → automate
              </Text>
            </Box>
          </Group>
        </Box>

        <Group gap="xs">
          <Tooltip label="Refresh current view" withArrow>
            <ActionIcon
              variant="light"
              radius="md"
              color="teal"
              aria-label="Global refresh"
              onClick={() => window.dispatchEvent(new Event(GLOBAL_REFRESH_EVENT))}
            >
              <IconRefresh size={18} />
            </ActionIcon>
          </Tooltip>
        </Group>
      </Group>
    </Box>
  );
}

function AppShellLayout() {
  return (
    <AppShell
      header={{ height: 60 }}
      navbar={{ width: 280, breakpoint: "sm" }}
      padding="sm"
      styles={{
        main: {
          background: "var(--mantine-color-teal-0)",
          minHeight: "100vh",
        },
      }}
    >
      <AppShell.Header>
        <AppHeader />
      </AppShell.Header>

      <AppShell.Navbar p="sm">
        <SideNav />
      </AppShell.Navbar>

      <AppShell.Main>
        <Outlet />
      </AppShell.Main>
    </AppShell>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShellLayout />}>
          <Route path="/" element={<Navigate to="/emails" replace />} />
          <Route path="/emails" element={<EmailsPage />} />
          <Route path="/subscriptions" element={<SubscriptionsPage />} />
          <Route path="/intents" element={<IntentsPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/stats" element={<StatsPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
