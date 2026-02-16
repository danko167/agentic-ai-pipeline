import { PropsWithChildren } from "react";
import { MantineProvider } from "@mantine/core";
import { render } from "@testing-library/react";


type RenderOptions = Parameters<typeof render>[1];

function Providers({ children }: PropsWithChildren) {
  return <MantineProvider>{children}</MantineProvider>;
}

export function renderWithProviders(ui: React.ReactElement, options?: RenderOptions) {
  return render(ui, { wrapper: Providers, ...options });
}
