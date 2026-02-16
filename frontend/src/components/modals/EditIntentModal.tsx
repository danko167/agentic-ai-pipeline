import { useEffect, useMemo, useState } from "react";
import { Badge, Button, Group, Modal, Select, Stack, TextInput, Textarea } from "@mantine/core";
import { IconMailbox } from "@tabler/icons-react";
import type { IntentItem } from "../../lib/types";

type EditIntentDraft = {
  name: string;
  description: string;
  examples: string; // newline separated
  replacementIntentId: string | null;
};

type EditIntentModalProps = {
  opened: boolean;
  onClose: () => void;

  intent: IntentItem | null;
  intents: IntentItem[];

  saving?: boolean;
  onSave: (payload: { name: string; description: string; examples: string[] }) => void | Promise<void>;

  onRequestDelete: (replacementIntentId: string | null) => void;
};

function parseExamples(value: string) {
  return value
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
}

export function EditIntentModal({
  opened,
  onClose,
  intent,
  intents,
  saving = false,
  onSave,
  onRequestDelete,
}: EditIntentModalProps) {
  const draft = useMemo<EditIntentDraft>(() => {
    if (!opened || !intent) {
      return {
        name: "",
        description: "",
        examples: "",
        replacementIntentId: null,
      };
    }

    return {
      name: intent.name ?? "",
      description: intent.description ?? "",
      examples: (intent.examples ?? []).join("\n"),
      replacementIntentId: null,
    };
  }, [opened, intent]);

  const [draftEdits, setDraftEdits] = useState<EditIntentDraft>(draft);

  useEffect(() => {
    setDraftEdits(draft);
  }, [draft]);

  const replacementOptions = useMemo(() => {
    if (!intent) return [];
    return intents
      .filter((i) => i.id !== intent.id)
      .filter((i) => i.mailbox_id === intent.mailbox_id)
      .map((i) => ({ value: i.id, label: i.name }));
  }, [intents, intent]);

  const canSave = !!intent && !!draftEdits.name.trim();

  return (
    <Modal size="lg" radius="md" opened={opened} onClose={onClose} title="Edit intent">
      <Stack gap="sm">
        {intent ? (
          <Badge variant="light" color="teal" leftSection={<IconMailbox size={18} />}>
            {intent.mailbox}
          </Badge>
        ) : null}

        <TextInput
          label="Name"
          value={draftEdits.name}
          onChange={(event) => {
            const value = event?.currentTarget?.value ?? "";
            setDraftEdits((d) => ({ ...d, name: value }));
          }}
        />

        <TextInput
          label="Description"
          radius="md"
          placeholder="Short description"
          value={draftEdits.description}
          onChange={(event) => {
            const value = event?.currentTarget?.value ?? "";
            setDraftEdits((d) => ({ ...d, description: value }));
          }}
        />

        <Textarea
          label="Examples (one per line)"
          value={draftEdits.examples}
          onChange={(event) => {
            const value = event?.currentTarget?.value ?? "";
            setDraftEdits((d) => ({ ...d, examples: value }));
          }}
        />

        <Select
          label="Reassign emails to"
          radius="md"
          placeholder={intent ? "Select replacement intent (same mailbox)" : "Select an intent"}
          data={replacementOptions}
          value={draftEdits.replacementIntentId}
          onChange={(value) => setDraftEdits((d) => ({ ...d, replacementIntentId: value }))}
          clearable
          disabled={!intent}
        />

        <Group justify="flex-end">
          <Button
            color="red"
            variant="light"
            radius="md"
            onClick={() => onRequestDelete(draftEdits.replacementIntentId)}
            disabled={!draftEdits.replacementIntentId || !intent}
          >
            Delete
          </Button>

          <Button variant="default" radius="md" onClick={onClose}>
            Cancel
          </Button>

          <Button
            color="teal"
            radius="md"
            loading={saving}
            disabled={!canSave}
            onClick={() =>
              onSave({
                name: draftEdits.name.trim(),
                description: draftEdits.description.trim(),
                examples: parseExamples(draftEdits.examples),
              })
            }
          >
            Save changes
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}
