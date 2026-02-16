from __future__ import annotations

import csv
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.db.models import ActionExecution, EmailMessage, LLMExtraction, M365Mailbox, Setting
from app.integrations.m365.messages import send_reply_message
from app.integrations.m365.utils import resolve_mailbox_identifier
from app.intent.client import generate_reply_text


log = logging.getLogger("exports.email")


def export_email_run(
    db,
    *,
    email: EmailMessage,
    extraction: LLMExtraction,
    mailbox_id: str | None,
    mode: str,
    run_id: str,
) -> bool:
    if mode != "ACTIVE":
        return False

    storage_location = _get_storage_location(db)
    if not storage_location:
        log.warning("Export skipped: storage_location not set")
        return False

    if _looks_like_url(storage_location):
        log.warning("Export skipped: storage_location looks like a URL")
        return False

    idempotency_key = _export_idempotency_key(email.id)
    existing = (
        db.query(ActionExecution)
        .filter(ActionExecution.idempotency_key == idempotency_key)
        .one_or_none()
    )
    if existing and existing.status == "SUCCESS":
        log.info("Export skipped: already exported email_id=%s", email.id)
        return False

    export_format = _get_export_format(db, mailbox_id)

    payload, flat_payload = _build_payload(email, extraction)

    action = existing
    if action is None:
        action = ActionExecution(
            run_id=run_id,
            action_type="EXPORT_EMAIL",
            idempotency_key=idempotency_key,
            status="PLANNED",
            attempts=1,
            input_payload={
                "mailbox": email.mailbox,
                "export_format": export_format,
                "storage_location": storage_location,
            },
            result_payload={},
        )
        db.add(action)
    else:
        action.status = "PLANNED"
        action.attempts = (action.attempts or 0) + 1
        action.input_payload = {
            "mailbox": email.mailbox,
            "export_format": export_format,
            "storage_location": storage_location,
        }
        action.error_message = None
    db.commit()
    db.refresh(action)

    try:
        output_path = _write_payload(
            storage_location=storage_location,
            mailbox=email.mailbox,
            export_format=export_format,
            payload=payload,
            flat_payload=flat_payload,
            received_at=email.received_at,
        )
        action.status = "SUCCESS"
        action.result_payload = {"path": str(output_path)}
        db.commit()
        return True
    except Exception as exc:
        action.status = "FAILED"
        action.error_message = str(exc)
        db.commit()
        raise


def _get_storage_location(db) -> str:
    row = db.get(Setting, "storage_location")
    if not row or not row.value:
        return ""
    return row.value.strip()


def _get_export_format(db, mailbox_id: str | None) -> str:
    if not mailbox_id:
        return "csv"
    row = db.get(M365Mailbox, mailbox_id)
    if not row or not row.export_format:
        return "csv"
    return row.export_format.strip().lower()


def _looks_like_url(value: str) -> bool:
    lowered = value.lower()
    return lowered.startswith("http://") or lowered.startswith("https://")


def _build_payload(email: EmailMessage, extraction: LLMExtraction) -> tuple[dict, dict]:
    fields = _extract_fields(extraction.parsed_json)
    confidence = extraction.confidence_final or extraction.confidence_model or 0

    payload = {
        "intent": extraction.intent,
        "confidence": confidence,
        "fields": fields,
        "email": {
            "id": email.id,
            "mailbox": email.mailbox,
            "from_email": email.from_email,
            "subject": email.subject,
            "received_at": _format_dt(email.received_at),
            "created_at": _format_dt(email.created_at),
            "provider_message_id": email.provider_message_id,
            "internet_message_id": email.internet_message_id,
            "body": email.body_normalized or email.body_raw,
        },
    }

    flat = {
        "email_id": email.id,
        "mailbox": email.mailbox,
        "from_email": email.from_email,
        "subject": email.subject,
        "received_at": _format_dt(email.received_at),
        "created_at": _format_dt(email.created_at),
        "intent": extraction.intent,
        "confidence": confidence,
        "body": email.body_normalized or email.body_raw,
    }

    for key in sorted(fields.keys()):
        value = fields.get(key)
        flat[key] = _stringify(value)

    return payload, flat


def _extract_fields(parsed_json: dict) -> dict:
    if not isinstance(parsed_json, dict):
        return {}
    fields = parsed_json.get("extracted_fields")
    if fields is None:
        fields = parsed_json.get("fields")
    return fields if isinstance(fields, dict) else {}


def _stringify(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, (str, int, float, bool)):
        return str(value)
    return json.dumps(value, ensure_ascii=True, sort_keys=True)


def _format_dt(value: datetime | None) -> str | None:
    if not value:
        return None
    return value.isoformat()


def _safe_mailbox_folder(mailbox: str) -> str:
    if not mailbox:
        return "unknown"
    return re.sub(r"[^A-Za-z0-9._-]+", "_", mailbox.strip())


def _safe_filename_part(value: str) -> str:
    if not value:
        return "unknown"
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", value.strip())
    return cleaned or "unknown"


def _export_idempotency_key(email_id: str) -> str:
    return f"export_email:{email_id}"


def _reply_idempotency_key(email_id: str) -> str:
    return f"reply_email:{email_id}"


def _should_send_reply(db, mailbox_id: str | None) -> bool:
    if not mailbox_id:
        return True
    row = db.get(M365Mailbox, mailbox_id)
    if not row:
        return True
    return bool(row.auto_reply_enabled)


def _write_payload(
    *,
    storage_location: str,
    mailbox: str,
    export_format: str,
    payload: dict,
    flat_payload: dict,
    received_at: datetime | None,
) -> Path:
    ext = export_format if export_format in ("csv", "xlsx", "json") else "csv"
    export_dir = Path(storage_location) / _safe_mailbox_folder(mailbox)
    export_dir.mkdir(parents=True, exist_ok=True)

    timestamp = received_at or datetime.now(timezone.utc)
    intent_label = _safe_filename_part(str(payload.get("intent") or "unknown"))
    base_name = f"{timestamp.strftime('%Y%m%d_%H%M%S_%f')}_{intent_label}"
    output_path = export_dir / f"{base_name}.{ext}"

    if ext == "json":
        _write_json(output_path, payload)
        return output_path
    if ext == "xlsx":
        _write_xlsx(output_path, flat_payload)
        return output_path

    _write_csv(output_path, flat_payload)
    return output_path


def send_auto_reply(
    db,
    email: EmailMessage,
    extraction: LLMExtraction,
    run_id: str,
    mailbox_id: str | None,
) -> bool:
    if not _should_send_reply(db, mailbox_id):
        log.info("Reply skipped: auto-reply disabled for mailbox=%s", email.mailbox)
        return False
    if not email.from_email:
        log.info("Reply skipped: missing sender for email_id=%s", email.id)
        return False

    idempotency_key = _reply_idempotency_key(email.id)
    existing = (
        db.query(ActionExecution)
        .filter(ActionExecution.idempotency_key == idempotency_key)
        .one_or_none()
    )
    if existing and existing.status == "SUCCESS":
        log.info("Reply skipped: already sent email_id=%s", email.id)
        return False

    action = existing
    if action is None:
        action = ActionExecution(
            run_id=run_id,
            action_type="REPLY_EMAIL",
            idempotency_key=idempotency_key,
            status="PLANNED",
            attempts=1,
            input_payload={
                "mailbox": email.mailbox,
                "to": email.from_email,
                "subject": email.subject,
            },
            result_payload={},
        )
        db.add(action)
    else:
        action.status = "PLANNED"
        action.attempts = (action.attempts or 0) + 1
        action.input_payload = {
            "mailbox": email.mailbox,
            "to": email.from_email,
            "subject": email.subject,
        }
        action.error_message = None
    db.commit()
    db.refresh(action)

    fields = _extract_fields(extraction.parsed_json)
    reply_text = generate_reply_text(
        subject=email.subject,
        body=email.body_normalized or email.body_raw,
        intent_name=extraction.intent,
        extracted_fields=fields,
    )

    mailbox_upn = resolve_mailbox_identifier(email.mailbox)
    send_reply_message(
        user_upn=mailbox_upn,
        to_address=email.from_email,
        subject=email.subject or "",
        body_text=reply_text,
        in_reply_to=email.internet_message_id,
        references=email.internet_message_id,
    )

    action.status = "SUCCESS"
    action.result_payload = {"to": email.from_email}
    db.commit()
    return True


def _write_json(path: Path, payload: dict) -> None:
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=True, indent=2, sort_keys=True)


def _write_csv(path: Path, payload: dict) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(payload.keys()))
        writer.writeheader()
        writer.writerow(payload)


def _write_xlsx(path: Path, payload: dict) -> None:
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Email Export"

    headers = list(payload.keys())
    sheet.append(headers)
    sheet.append([payload.get(key) for key in headers])

    workbook.save(path)
