import { screen } from "@testing-library/react";
import { PageHeader } from "../PageHeader";
import { renderWithProviders } from "../../test/render";


describe("PageHeader", () => {
  it("renders title and subtitle", () => {
    renderWithProviders(
      <PageHeader
        title="Settings"
        subtitle="Global configuration"
      />
    );

    expect(screen.getByText("Settings")).toBeInTheDocument();
    expect(screen.getByText("Global configuration")).toBeInTheDocument();
  });

  it("renders badges when provided", () => {
    renderWithProviders(
      <PageHeader
        title="Emails"
        badges={<span>Badge</span>}
      />
    );

    expect(screen.getByText("Emails")).toBeInTheDocument();
    expect(screen.getByText("Badge")).toBeInTheDocument();
  });
});
