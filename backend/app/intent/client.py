import json
import logging
import time

import httpx

from app.core.config import settings
from app.db.models import Intent
from app.intent.parsing import _extract_json, _extract_response_text, _truncate
from app.intent.prompt import _build_prompt, _build_extraction_prompt
from app.intent.schema import _build_intent_schema, _build_extraction_schema

log = logging.getLogger("intent.pipeline")


def _extract_usage(data: dict) -> dict:
    usage = data.get("usage") if isinstance(data, dict) else None
    if not isinstance(usage, dict):
        return {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

    prompt_tokens = usage.get("prompt_tokens")
    completion_tokens = usage.get("completion_tokens")
    total_tokens = usage.get("total_tokens")

    if prompt_tokens is None:
        prompt_tokens = usage.get("input_tokens")
    if completion_tokens is None:
        completion_tokens = usage.get("output_tokens")

    prompt_tokens = int(prompt_tokens or 0)
    completion_tokens = int(completion_tokens or 0)
    total_tokens = int(total_tokens or (prompt_tokens + completion_tokens))

    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
    }


def _post_with_retries(client: httpx.Client, url: str, payload: dict, headers: dict) -> httpx.Response:
    last_exc: Exception | None = None
    for attempt in range(settings.OPENAI_MAX_RETRIES):
        try:
            res = client.post(url, headers=headers, json=payload)
            res.raise_for_status()
            return res
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code if exc.response else None
            if status in {429, 500, 502, 503, 504}:
                last_exc = exc
            else:
                raise
        except httpx.RequestError as exc:
            last_exc = exc

        backoff = settings.OPENAI_RETRY_BACKOFF_SECONDS * (2 ** attempt)
        time.sleep(backoff)

    if last_exc:
        raise last_exc
    raise RuntimeError("OpenAI request failed without exception")


def _call_openai_schema(prompt: str, schema: dict) -> tuple[dict, str, dict]:
    _ = schema
    base_payload = {
        "model": settings.OPENAI_MODEL,
        "messages": [
            {"role": "system", "content": "You are a precise JSON generator."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
    }

    headers = {
        "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
        "Content-Type": "application/json",
    }

    with httpx.Client(timeout=settings.OPENAI_TIMEOUT_SECONDS) as client:
        res = _post_with_retries(
            client,
            "https://api.openai.com/v1/chat/completions",
            base_payload,
            headers,
        )

    data = res.json()
    content = _extract_response_text(data)
    usage = _extract_usage(data)
    log.debug("intent_pipeline.response content=%s", _truncate(content, 4000))
    return _extract_json(content), content, usage


def classify_intent(
    subject: str,
    body: str,
    intents: list[Intent],
    field_config: list[dict] | None = None,
    feedback_examples: dict[str, dict[str, list[str]]] | None = None,
    allow_field_suggestions: bool = False,
) -> tuple[dict, str, dict]:
    if not settings.OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is not set")

    log.info(
        "intent_pipeline.classify start model=%s intents=%d field_config=%d",
        settings.OPENAI_MODEL,
        len(intents),
        len(field_config or []),
    )

    prompt = _build_prompt(
        subject,
        body,
        intents,
        field_config,
        feedback_examples,
        allow_field_suggestions=allow_field_suggestions,
    )
    if settings.LOG_PII:
        log.debug("intent_pipeline.prompt subject=%s", _truncate(subject, 200))
        log.debug("intent_pipeline.prompt body=%s", _truncate(body, 1000))
        log.debug("intent_pipeline.prompt content=%s", _truncate(prompt, 4000))

    strict_schema = _build_intent_schema(field_config)
    return _call_openai_schema(prompt, strict_schema)


def extract_fields(
    subject: str,
    body: str,
    intent_name: str,
    field_config: list[dict] | None = None,
) -> tuple[dict, str, dict]:
    if not settings.OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is not set")

    if not field_config:
        return {"extracted_fields": {}}, "", {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

    log.info(
        "intent_pipeline.extract_fields start model=%s fields=%d",
        settings.OPENAI_MODEL,
        len(field_config or []),
    )

    prompt = _build_extraction_prompt(subject, body, intent_name, field_config)
    if settings.LOG_PII:
        log.debug("intent_pipeline.extract_prompt subject=%s", _truncate(subject, 200))
        log.debug("intent_pipeline.extract_prompt body=%s", _truncate(body, 1000))
        log.debug("intent_pipeline.extract_prompt content=%s", _truncate(prompt, 4000))

    strict_schema = _build_extraction_schema(field_config)
    return _call_openai_schema(prompt, strict_schema)


def generate_reply_text(
    subject: str,
    body: str,
    intent_name: str,
    extracted_fields: dict | None = None,
) -> str:
    if not settings.OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is not set")

    safe_intent = (intent_name or "unknown").strip() or "unknown"
    field_json = json.dumps(extracted_fields or {}, ensure_ascii=True, sort_keys=True)

    prompt = (
        "You write short, polite customer email replies. "
        "Only confirm that the email has been received. "
        "Do NOT ask any questions and do NOT request more information. "
        "Do NOT mention specific extracted details. "
        "Keep it to 1-2 sentences, plain text, no markdown.\n\n"
        f"Intent: {safe_intent}\n"
        f"Extracted fields (may be empty): {field_json}\n\n"
        "Original email:\n"
        f"Subject: {subject}\n"
        f"Body: {body}\n"
    )

    payload = {
        "model": settings.OPENAI_MODEL,
        "messages": [
            {"role": "system", "content": "You are a concise support agent."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.3,
    }

    headers = {
        "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
        "Content-Type": "application/json",
    }

    with httpx.Client(timeout=settings.OPENAI_TIMEOUT_SECONDS) as client:
        res = _post_with_retries(client, "https://api.openai.com/v1/chat/completions", payload, headers)

    data = res.json()
    text = _extract_response_text(data)
    return text.strip()
