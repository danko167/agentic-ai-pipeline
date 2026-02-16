import { fireEvent, screen } from "@testing-library/react";
import { describe, it, vi } from "vitest";
import { ConfirmModal } from "../ConfirmModal";
import { renderWithProviders } from "../../../test/render";

describe("ConfirmModal", () => {
  it("calls handlers on confirm and cancel", () => {
    const onConfirm = vi.fn();
    const onClose = vi.fn();

    renderWithProviders(
      <ConfirmModal
        opened
        title="Delete intent"
        message="Delete this intent?"
        onConfirm={onConfirm}
        onClose={onClose}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: "Confirm" }));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));

    expect(onConfirm).toHaveBeenCalledTimes(1);
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
