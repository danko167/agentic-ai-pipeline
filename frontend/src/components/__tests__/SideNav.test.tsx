import { screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { SideNav } from "../SideNav";
import { renderWithProviders } from "../../test/render";


describe("SideNav", () => {
  it("renders nav sections and links", () => {
    renderWithProviders(
      <MemoryRouter initialEntries={["/intents"]}>
        <SideNav />
      </MemoryRouter>
    );

    expect(screen.getByText("Operations")).toBeInTheDocument();
    expect(screen.getByText("Configuration")).toBeInTheDocument();
    expect(screen.getByText("Insights")).toBeInTheDocument();

    expect(screen.getByText("Emails")).toBeInTheDocument();
    expect(screen.getByText("Mailboxes & ingestion")).toBeInTheDocument();
    expect(screen.getByText("Intents & extraction")).toBeInTheDocument();
    expect(screen.getByText("Settings")).toBeInTheDocument();
    expect(screen.getByText("Stats")).toBeInTheDocument();
  });
});
