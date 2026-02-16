from app.db.models import EmailMessage, Intent, ReviewFeedback
from app.intent.constants import LABEL_MAX_CHARS, LABEL_MAX_WORDS
from app.intent.parsing import _truncate


def _render_field_config(field_config: list[dict] | None) -> str:
    if not field_config:
        return "(none)"

    lines = []
    for field in field_config:
        if not isinstance(field, dict):
            continue

        name = str(field.get("name") or "").strip()
        if not name:
            continue

        field_type = str(field.get("type") or "").strip()
        description = str(field.get("description") or "").strip()
        required = field.get("required")
        pattern = str(field.get("pattern") or field.get("regex") or "").strip()
        hint = str(field.get("hint") or "").strip()
        examples = field.get("examples") or []

        example_list: list[str] = []
        if isinstance(examples, list):
            example_list = [str(item).strip() for item in examples if str(item).strip()]
        elif isinstance(examples, str):
            example_list = [examples.strip()] if examples.strip() else []

        parts = [name]
        if field_type:
            parts.append(f"type={field_type}")
        if isinstance(required, bool):
            parts.append(f"required={str(required).lower()}")
        if description:
            parts.append(f"desc={description}")
        if pattern:
            parts.append(f"pattern={pattern}")
        if hint:
            parts.append(f"hint={hint}")
        if example_list:
            parts.append("examples=" + " | ".join(example_list))

        lines.append("- " + ", ".join(parts))

    return "\n".join(lines) if lines else "(none)"


def _enforce_short_label(name: str, max_words: int = LABEL_MAX_WORDS, max_chars: int = LABEL_MAX_CHARS) -> str:
    """
    Enforce a compact label without language-specific rules:
    - trim
    - replace underscores with spaces
    - collapse whitespace
    - cut to max_words and max_chars
    - lowercase
    """
    s = (name or "").strip()
    if not s:
        return "unknown"

    s = s.replace("_", " ")
    s = " ".join(s.split())
    if not s:
        return "unknown"

    if len(s) > max_chars:
        s = s[:max_chars].rstrip()

    words = s.split()
    if len(words) > max_words:
        s = " ".join(words[:max_words])

    return s.lower()


def _format_feedback_example(subject: str, body: str) -> str:
    combined = f"Subject: {subject} | Body: {body}"
    return _truncate(combined.replace("\n", " ").strip(), 240)


def _collect_feedback_examples(db, limit_per_intent: int = 2) -> dict[str, dict[str, list[str]]]:
    rows = (
        db.query(ReviewFeedback, EmailMessage)
        .join(EmailMessage, ReviewFeedback.email_id == EmailMessage.id)
        .order_by(ReviewFeedback.created_at.desc())
        .limit(100)
        .all()
    )

    samples: dict[str, dict[str, list[str]]] = {}
    for feedback, email in rows:
        subject = email.subject or ""
        body = email.body_normalized or email.body_raw or ""
        example = _format_feedback_example(subject, body)

        if feedback.is_correct:
            bucket = samples.setdefault(feedback.correct_intent, {"pos": [], "neg": []})
            if len(bucket["pos"]) < limit_per_intent:
                bucket["pos"].append(example)
            continue

        if feedback.predicted_intent:
            bucket = samples.setdefault(feedback.predicted_intent, {"pos": [], "neg": []})
            if len(bucket["neg"]) < limit_per_intent:
                bucket["neg"].append(example)

        if feedback.correct_intent:
            bucket = samples.setdefault(feedback.correct_intent, {"pos": [], "neg": []})
            if len(bucket["pos"]) < limit_per_intent:
                bucket["pos"].append(example)

    return samples


def _build_prompt(
    subject: str,
    body: str,
    intents: list[Intent],
    field_config: list[dict] | None,
    feedback_examples: dict[str, dict[str, list[str]]] | None = None,
    allow_field_suggestions: bool = False,
) -> str:
    intent_lines = []
    for intent in intents:
        examples = "; ".join(intent.examples[:3]) if intent.examples else ""
        line = f"- {intent.name}: {intent.description}" + (f" Examples: {examples}" if examples else "")

        feedback = (feedback_examples or {}).get(intent.name)
        if feedback:
            pos_examples = feedback.get("pos", [])
            neg_examples = feedback.get("neg", [])
            if pos_examples:
                line += " Positive: " + " | ".join(pos_examples)
            if neg_examples:
                line += " Negative: " + " | ".join(neg_examples)

        intent_lines.append(line)

    intent_block = "\n".join(intent_lines) if intent_lines else "(none)"

    # Always include open-set escape
    if intent_block == "(none)":
        intent_block = "- other: none of the above / no known intents"
    else:
        intent_block += "\n- other: none of the above / does not match any known intent"

    fields_block = _render_field_config(field_config)

    empty_intents_note = (
        "EMPTY TAXONOMY RULE:\n"
        "- There are no known intents yet.\n"
        "- You MUST choose 'other', set create_new_intent=true, and propose a new_intent_name.\n"
        "\n"
        if not intents
        else ""
    )

    suggestions_note = (
        "FIELD SUGGESTION RULES:\n"
        "- There are no confirmed fields for this intent.\n"
        "- You MUST propose 1-3 suggested_fields (array of objects).\n"
        "- Each suggested_fields item should include: name, type, description, required, pattern, hint, examples.\n"
        "- Keep suggested field names short and snake_case (e.g. order_id).\n"
        "- Return an empty array ONLY if there are truly no reasonable fields.\n"
        "\n"
        if allow_field_suggestions
        else ""
    )

    return (
        "You are a TAXONOMY CLASSIFIER for customer emails.\n"
        "Your task is to assign a SHORT CATEGORY LABEL.\n"
        "Return JSON only. No markdown.\n"
        "\n"
        + empty_intents_note
        + "INTENT LABEL RULES (CRITICAL):\n"
        "- intent_name is a CATEGORY LABEL, not a sentence.\n"
        "- It must be 1 to 3 words maximum.\n"
        "- Use spaces between words.\n"
        "- No underscores.\n"
        "- Lowercase only.\n"
        "- Do NOT describe the action.\n"
        "- Do NOT start with words like: customer, user, client, request, asking, wants.\n"
        "\n"
        "GOOD examples:\n"
        "  - order\n"
        "  - cancellation\n"
        "  - delivery change\n"
        "  - address update\n"
        "  - refund\n"
        "  - inquiry\n"
        "\n"
        "BAD examples (DO NOT DO THIS):\n"
        "  - customer requests to\n"
        "  - customer requests to change delivery\n"
        "  - user is asking about delivery\n"
        "  - wants to change delivery time\n"
        "\n"
        "OPEN-SET RULE:\n"
        "- If the email does NOT match any known intent, choose 'other'.\n"
        "- If you choose 'other', set create_new_intent=true.\n"
        "- If create_new_intent=true, you MUST provide new_intent_name (same label rules).\n"
        "- new_intent_description can be a full explanatory sentence.\n"
        "\n"
        "SCORING RULES:\n"
        "- Return intent_scores with ONE entry per known intent PLUS 'other'.\n"
        "- Each score must be between 0.0 and 1.0.\n"
        "- Scores must sum to 1.0 (approximately).\n"
        "\n"
        "Known intents:\n"
        f"{intent_block}\n"
        "\n"
        "Fields to extract (return them in extracted_fields):\n"
        f"{fields_block}\n"
        "\n"
        + suggestions_note
        +
        "Email:\n"
        f"Subject: {subject}\n"
        f"Body: {body}\n"
        "\n"
        "Respond with JSON having keys:\n"
        "intent_name (string), intent_scores (array of {intent, score}), "
        "create_new_intent (bool), new_intent_name (string), new_intent_description (string), "
        "new_intent_examples (array of strings), extracted_fields (object with keys from the field list), "
        "suggested_fields (array of field objects).\n"
    )


def _build_extraction_prompt(
    subject: str,
    body: str,
    intent_name: str,
    field_config: list[dict] | None,
) -> str:
    fields_block = _render_field_config(field_config)
    intent_label = (intent_name or "unknown").strip() or "unknown"

    return (
        "You extract structured fields from customer emails.\n"
        "Return JSON only. No markdown.\n"
        "If a field value is not present, return null.\n"
        "\n"
        f"Intent: {intent_label}\n"
        "Fields to extract:\n"
        f"{fields_block}\n"
        "\n"
        "Email:\n"
        f"Subject: {subject}\n"
        f"Body: {body}\n"
        "\n"
        "Respond with JSON having key: extracted_fields (object with keys from the field list).\n"
    )
