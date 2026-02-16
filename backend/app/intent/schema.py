from app.intent.constants import LABEL_MAX_CHARS, LABEL_PATTERN


def _json_type_for_field(field_type: str) -> dict:
    t = (field_type or "").strip().lower()

    if t in ("string", "text"):
        return {"type": ["string", "null"]}
    if t in ("number", "float", "decimal"):
        return {"type": ["number", "null"]}
    if t in ("integer", "int"):
        return {"type": ["integer", "null"]}
    if t in ("boolean", "bool"):
        return {"type": ["boolean", "null"]}
    if t == "array":
        return {"type": ["array", "null"], "items": {}}

    return {"type": ["string", "null"]}


def _field_definition_schema() -> dict:
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "name": {"type": ["string", "null"]},
            "type": {"type": ["string", "null"]},
            "description": {"type": ["string", "null"]},
            "required": {"type": ["boolean", "null"]},
            "pattern": {"type": ["string", "null"]},
            "hint": {"type": ["string", "null"]},
            "examples": {
                "type": ["array", "null"],
                "items": {"type": "string"},
            },
        },
        "required": [
            "name",
            "type",
            "description",
            "required",
            "pattern",
            "hint",
            "examples",
        ],
    }


def _build_intent_schema(field_config: list[dict] | None) -> dict:
    extracted_fields_schema: dict = {
        "type": "object",
        "additionalProperties": {
            "type": ["string", "number", "integer", "boolean", "null"]
        },
    }

    score_item_schema = {
        "type": "object",
        "additionalProperties": False,
        "properties": {"intent": {"type": "string"}, "score": {"type": "number"}},
        "required": ["intent", "score"],
    }

    label_schema = {"type": "string", "maxLength": LABEL_MAX_CHARS, "pattern": LABEL_PATTERN}

    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "intent_name": label_schema,
            "intent_scores": {"type": "array", "items": score_item_schema},
            "create_new_intent": {"type": "boolean"},
            "new_intent_name": label_schema,
            "new_intent_description": {"type": "string"},
            "new_intent_examples": {"type": "array", "items": {"type": "string"}},
            "extracted_fields": extracted_fields_schema,
            "suggested_fields": {"type": "array", "items": _field_definition_schema()},
        },
        "required": [
            "intent_name",
            "intent_scores",
            "create_new_intent",
            "new_intent_name",
            "new_intent_description",
            "new_intent_examples",
            "extracted_fields",
            "suggested_fields",
        ],
    }


def _build_extraction_schema(field_config: list[dict] | None) -> dict:
    extracted_fields_schema: dict = {
        "type": "object",
        "additionalProperties": {
            "type": ["string", "number", "integer", "boolean", "null"]
        },
    }

    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "extracted_fields": extracted_fields_schema,
        },
        "required": ["extracted_fields"],
    }
