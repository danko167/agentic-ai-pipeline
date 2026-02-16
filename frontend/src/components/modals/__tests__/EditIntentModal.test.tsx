import { fireEvent, screen } from "@testing-library/react";
import { afterEach, describe, it, vi } from "vitest";
import { EditIntentModal } from "../EditIntentModal";
import { renderWithProviders } from "../../../test/render";
import type { IntentItem } from "../../../lib/types";

afterEach(() => {
  vi.clearAllMocks();
});

describe("EditIntentModal", () => {
  it("saves trimmed values and parsed examples", () => {
    const onSave = vi.fn();
    const onRequestDelete = vi.fn();

    const intent: IntentItem = {
      id: "intent-1",
      mailbox_id: "mailbox-1",
      mailbox: "ops@contoso.com",
      name: "Order Status",
      description: "Track orders",
      examples: ["example"],
      field_count: 0,
      field_names: [],
      created_at: "2024-01-01T00:00:00Z",
      updated_at: "2024-01-01T00:00:00Z",
    };

    renderWithProviders(
      <EditIntentModal
        opened
        onClose={() => { }}
        intent={intent}
        intents={[intent]}
        onSave={onSave}
        onRequestDelete={onRequestDelete}
      />
    );

    fireEvent.change(screen.getByLabelText("Name"), {
      target: { value: "  Updated " },
    });
    fireEvent.change(screen.getByLabelText("Description"), {
      target: { value: "  New desc " },
    });
    fireEvent.change(screen.getByLabelText("Examples (one per line)"), {
      target: { value: "one\n two " },
    });

    fireEvent.click(screen.getByRole("button", { name: "Save changes" }));

    expect(onSave).toHaveBeenCalledWith({
      name: "Updated",
      description: "New desc",
      examples: ["one", "two"],
    });
  });
});
