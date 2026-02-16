import hashlib
import json


def _hash_prompt(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def _truncate(value: str, limit: int = 4000) -> str:
    if len(value) <= limit:
        return value
    return value[:limit] + "... [truncated]"


def _extract_json(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("{") and raw.endswith("}"):
        return json.loads(raw)

    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(raw[start : end + 1])

    raise ValueError("No JSON object found in model output")


def _extract_response_text(data: dict) -> str:
    # Responses API convenience field
    output_text = data.get("output_text")
    if isinstance(output_text, str) and output_text:
        return output_text

    # Responses API full structure
    output = data.get("output")
    if isinstance(output, list):
        for item in output:
            if not isinstance(item, dict):
                continue
            content = item.get("content")
            if not isinstance(content, list):
                continue
            for chunk in content:
                if not isinstance(chunk, dict):
                    continue
                if chunk.get("type") in ("output_text", "text") and isinstance(chunk.get("text"), str):
                    return chunk["text"]

    # Chat Completions API structure
    choices = data.get("choices")
    if isinstance(choices, list) and choices:
        message = choices[0].get("message") if isinstance(choices[0], dict) else None
        if isinstance(message, dict) and isinstance(message.get("content"), str):
            return message["content"]

    raise ValueError("No response text found in model output")


def _normalize_intent_name(name: str) -> str:
    # Storage normalization (underscores)
    return "_".join(str(name or "").strip().lower().split())


def _normalize_score(value: object) -> float:
    try:
        score = float(value)
    except (TypeError, ValueError):
        return 0.0

    if score <= 1.0:
        return max(0.0, min(1.0, score))

    if score <= 100.0:
        return max(0.0, min(1.0, score / 100.0))

    return 1.0
