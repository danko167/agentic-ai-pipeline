import json
import logging
from datetime import datetime, timezone

from app.core.config import settings
from app.db.models import Intent, LLMExtraction, PipelineRun, PolicyDecisionRecord, ValidationResult, M365MailboxIntentFieldConfig, M365Mailbox
from app.intent.client import classify_intent, extract_fields
from app.intent.constants import PROMPT_VERSION
from app.exports.email_export import export_email_run, send_auto_reply
from app.intent.entities import enhance_extracted_fields
from app.intent.parsing import _hash_prompt, _normalize_intent_name, _truncate
from app.intent.prompt import _build_prompt, _collect_feedback_examples, _enforce_short_label
from app.integrations.m365.messages import get_or_create_mail_folder, move_message_to_folder
from app.integrations.m365.utils import resolve_mailbox_identifier
from app.intent.scoring import (
    _fallback_intent_name,
    _final_confidence,
    _normalized_entropy,
    _pick_top_intent,
    _schema_completeness,
    _score_distribution,
    _top_two,
    _validation_pass_rate,
)

log = logging.getLogger("intent.pipeline")


def _filter_confirmed_fields(field_config: list[dict] | None) -> list[dict]:
    confirmed: list[dict] = []
    for field in field_config or []:
        if not isinstance(field, dict):
            continue
        status = str(field.get("status") or "").strip().lower()
        if status == "suggested":
            continue
        confirmed.append(field)
    return confirmed


def _normalize_suggested_fields(suggested_fields: list[dict] | None) -> list[dict]:
    normalized: list[dict] = []
    for field in suggested_fields or []:
        if not isinstance(field, dict):
            continue
        name = str(field.get("name") or "").strip()
        if not name:
            continue

        examples = field.get("examples")
        example_list: list[str] = []
        if isinstance(examples, list):
            example_list = [str(item).strip() for item in examples if str(item).strip()]
        elif isinstance(examples, str) and examples.strip():
            example_list = [examples.strip()]

        normalized.append(
            {
                "name": name,
                "type": str(field.get("type") or "").strip() or "string",
                "description": str(field.get("description") or "").strip() or None,
                "required": bool(field.get("required")) if "required" in field else False,
                "pattern": str(field.get("pattern") or "").strip() or None,
                "hint": str(field.get("hint") or "").strip() or None,
                "examples": example_list or None,
                "status": "suggested",
            }
        )

    return normalized


def _merge_suggested_fields(existing: list[dict] | None, suggested: list[dict]) -> list[dict]:
    existing_list = list(existing or [])
    existing_names = {
        str(item.get("name") or "").strip().lower()
        for item in existing_list
        if isinstance(item, dict)
    }

    for field in suggested:
        name = str(field.get("name") or "").strip().lower()
        if not name or name in existing_names:
            continue
        existing_list.append(field)
        existing_names.add(name)

    return existing_list


def _store_suggested_fields(
    db,
    mailbox_id: str | None,
    intent_name: str,
    suggested_fields: list[dict],
) -> None:
    if not mailbox_id or not intent_name or not suggested_fields:
        return

    normalized = _normalize_intent_name(intent_name)
    intents = db.query(Intent).filter(Intent.mailbox_id == mailbox_id).all()
    intent_row = next(
        (intent for intent in intents if _normalize_intent_name(intent.name) == normalized),
        None,
    )
    if not intent_row:
        return

    row = (
        db.query(M365MailboxIntentFieldConfig)
        .filter(M365MailboxIntentFieldConfig.mailbox_id == mailbox_id)
        .filter(M365MailboxIntentFieldConfig.intent_id == intent_row.id)
        .one_or_none()
    )

    normalized_suggestions = _normalize_suggested_fields(suggested_fields)
    if not normalized_suggestions:
        return

    if not row:
        row = M365MailboxIntentFieldConfig(
            mailbox_id=mailbox_id,
            intent_id=intent_row.id,
            field_config=normalized_suggestions,
        )
        db.add(row)
        db.commit()
        return

    merged = _merge_suggested_fields(row.field_config, normalized_suggestions)
    if merged != row.field_config:
        row.field_config = merged
        db.commit()


def _request_suggested_fields(
    subject: str,
    body: str,
    intents: list[Intent],
    feedback_examples: dict[str, dict[str, list[str]]] | None,
) -> list[dict]:
    try:
        parsed, _raw, _usage = classify_intent(
            subject=subject,
            body=body,
            intents=intents,
            field_config=[],
            feedback_examples=feedback_examples,
            allow_field_suggestions=True,
        )
    except Exception:
        log.exception("intent_pipeline.suggest_fields_failed")
        return []

    suggested_fields = parsed.get("suggested_fields")
    return suggested_fields if isinstance(suggested_fields, list) else []


def _resolve_intent_config(
    db,
    mailbox_id: str | None,
    intent_name: str,
) -> tuple[list[dict], bool]:
    if not mailbox_id or not intent_name or intent_name == "unknown":
        return [], False

    normalized = _normalize_intent_name(intent_name)
    intents = db.query(Intent).all()
    intent_row = next(
        (intent for intent in intents if _normalize_intent_name(intent.name) == normalized),
        None,
    )
    if not intent_row:
        return [], False

    row = (
        db.query(M365MailboxIntentFieldConfig)
        .filter(M365MailboxIntentFieldConfig.mailbox_id == mailbox_id)
        .filter(M365MailboxIntentFieldConfig.intent_id == intent_row.id)
        .one_or_none()
    )
    if not row:
        return [], False

    return _filter_confirmed_fields(row.field_config or []), True


def _merge_usage(base: dict, extra: dict) -> dict:
    return {
        "prompt_tokens": int(base.get("prompt_tokens", 0)) + int(extra.get("prompt_tokens", 0)),
        "completion_tokens": int(base.get("completion_tokens", 0)) + int(extra.get("completion_tokens", 0)),
        "total_tokens": int(base.get("total_tokens", 0)) + int(extra.get("total_tokens", 0)),
    }


def _is_confirmed_intent(db, mailbox_id: str | None, intent_name: str) -> bool:
    if not mailbox_id or not intent_name:
        return False

    normalized = _normalize_intent_name(intent_name)
    intents = db.query(Intent).filter(Intent.mailbox_id == mailbox_id).all()
    return any(_normalize_intent_name(intent.name) == normalized for intent in intents)


def _should_move_emails(db, mailbox_id: str | None) -> bool:
    if not mailbox_id:
        return True
    mailbox = db.get(M365Mailbox, mailbox_id)
    if not mailbox:
        return True
    return bool(mailbox.move_emails_to_intent_folders)


def _move_message_to_intent_folder(db, email, intent_name: str, mailbox_id: str | None, mode: str) -> None:
    if not _should_move_emails(db, mailbox_id):
        return
    if not mailbox_id:
        return
    if not intent_name or intent_name in ("unknown", "other"):
        return
    if not _is_confirmed_intent(db, mailbox_id, intent_name):
        return

    message_id = getattr(email, "provider_message_id", None)
    mailbox = getattr(email, "mailbox", None)
    if not message_id or not mailbox:
        return

    mailbox_upn = resolve_mailbox_identifier(mailbox)
    folder_id = get_or_create_mail_folder(mailbox_upn, intent_name)
    move_message_to_folder(mailbox_upn, message_id, folder_id)


def run_intent_pipeline(
    db,
    email,
    mode: str,
    mailbox_id: str | None = None,
) -> PipelineRun:
    intents = db.query(Intent).all()
    feedback_examples = _collect_feedback_examples(db)

    log.info(
        "intent_pipeline.run start email_id=%s mailbox=%s mode=%s intents=%d",
        getattr(email, "id", "unknown"),
        getattr(email, "mailbox", "unknown"),
        mode,
        len(intents),
    )

    run = PipelineRun(email_id=email.id, mode=mode, status="CREATED")
    db.add(run)
    db.commit()
    db.refresh(run)

    prompt = _build_prompt(
        email.subject,
        email.body_normalized or email.body_raw,
        intents,
        [],
        feedback_examples,
    )
    prompt_hash = _hash_prompt(prompt)
    log.debug("intent_pipeline.prompt_hash %s", prompt_hash)

    extraction_errors: list[dict] = []
    parsed: dict = {}
    intent_name = "unknown"
    confidence_model = 0
    confidence_final = 0
    usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

    try:
        confirmed_field_config: list[dict] = []
        parsed, raw_output, usage = classify_intent(
            subject=email.subject,
            body=email.body_normalized or email.body_raw,
            intents=intents,
            field_config=confirmed_field_config,
            feedback_examples=feedback_examples,
            allow_field_suggestions=False,
        )

        log.debug("intent_pipeline.parsed_json %s", _truncate(json.dumps(parsed, default=str), 4000))

        picked = _pick_top_intent(parsed)
        picked_label = _enforce_short_label(picked)  # defensive (should already match schema)
        picked_norm = _normalize_intent_name(picked_label)
        other_won = picked_norm == "other"

        # If "other" wins, force taxonomy growth
        if other_won:
            parsed["create_new_intent"] = True

        extracted_fields = parsed.get("extracted_fields") or {}
        if not isinstance(extracted_fields, dict):
            extracted_fields = {}

        intent_field_config, has_override = _resolve_intent_config(
            db=db,
            mailbox_id=mailbox_id,
            intent_name=picked_label,
        )

        suggested_fields = parsed.get("suggested_fields")
        if not isinstance(suggested_fields, list):
            suggested_fields = []

        if has_override:
            extracted_fields = {}
            if intent_field_config:
                extracted_payload, extract_raw, extract_usage = extract_fields(
                    subject=email.subject,
                    body=email.body_normalized or email.body_raw,
                    intent_name=picked_label,
                    field_config=intent_field_config,
                )
                raw_output = "\n\n# extraction\n".join([raw_output, extract_raw]).strip()
                usage = _merge_usage(usage, extract_usage)
                extracted_fields = extracted_payload.get("extracted_fields") or {}
                if not isinstance(extracted_fields, dict):
                    extracted_fields = {}

        if not intent_field_config:
            if not suggested_fields:
                suggested_fields = _request_suggested_fields(
                    subject=email.subject,
                    body=email.body_normalized or email.body_raw,
                    intents=intents,
                    feedback_examples=feedback_examples,
                )
            if suggested_fields:
                _store_suggested_fields(db, mailbox_id, picked_label, suggested_fields)

        active_field_config = intent_field_config if has_override else confirmed_field_config

        enhanced_fields, field_sources = enhance_extracted_fields(
            subject=email.subject,
            body=email.body_normalized or email.body_raw,
            field_config=active_field_config,
            extracted_fields=extracted_fields,
        )
        parsed["extracted_fields"] = enhanced_fields
        if field_sources:
            parsed["extracted_field_sources"] = field_sources

        confidence_model, confidence_final = _final_confidence(
            parsed=parsed,
            field_config=active_field_config,
            extracted_fields=enhanced_fields,
            known_intent_count=len(intents),
        )

        # Decide final stored intent_name
        if parsed.get("create_new_intent"):
            intent_name = _fallback_intent_name(parsed)
            if intent_name == "unknown":
                intent_name = picked_norm if picked_norm else "unknown"
        else:
            intent_name = picked_norm if picked_norm else "unknown"

        if not intent_name:
            intent_name = "unknown"

        # Log debug distribution
        dist = _score_distribution(parsed)
        top1, top2 = _top_two(dist)
        p1 = top1[1] if top1 else 0.0
        p2 = top2[1] if top2 else 0.0

        log.info(
            "intent_pipeline.scores intent=%s model=%s final=%s p1=%.3f p2=%.3f margin=%.3f peaked=%.3f schema=%.3f validation=%.3f other=%s known=%d",
            intent_name,
            confidence_model,
            confidence_final,
            p1,
            p2,
            max(0.0, p1 - p2),
            _normalized_entropy(dist),
            _schema_completeness(active_field_config, enhanced_fields),
            _validation_pass_rate(active_field_config, enhanced_fields),
            str(other_won).lower(),
            len(intents),
        )

        # Intents are created only via user confirmation or manual entry.

        extraction = LLMExtraction(
            run_id=run.id,
            model=settings.OPENAI_MODEL,
            prompt_version=PROMPT_VERSION,
            prompt_hash=prompt_hash,
            raw_output=raw_output,
            parsed_json=parsed,
            intent=intent_name,
            confidence_model=confidence_model,
            confidence_final=confidence_final,
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
            total_tokens=usage.get("total_tokens", 0),
        )
        db.add(extraction)

        validation = ValidationResult(
            run_id=run.id,
            passed=confidence_final > 0,
            score=confidence_final,
            errors=[],
        )
        db.add(validation)

    except Exception as e:
        extraction_errors.append({"code": "classification_failed", "message": str(e)})
        log.exception("intent_pipeline.failed email_id=%s", getattr(email, "id", "unknown"))

        extraction = LLMExtraction(
            run_id=run.id,
            model=settings.OPENAI_MODEL,
            prompt_version=PROMPT_VERSION,
            prompt_hash=prompt_hash,
            raw_output=str(e),
            parsed_json={},
            intent="unknown",
            confidence_model=0,
            confidence_final=0,
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
        )
        db.add(extraction)

        validation = ValidationResult(
            run_id=run.id,
            passed=False,
            score=0,
            errors=extraction_errors,
        )
        db.add(validation)

    decision = PolicyDecisionRecord(
        run_id=run.id,
        decision="PLAN_ONLY",
        reason="ACTIVE mode not executing actions yet" if mode == "ACTIVE" else "OBSERVE mode",
        planned_actions=[],
    )
    db.add(decision)

    run.status = "COMPLETED"
    run.completed_at = datetime.now(timezone.utc)
    db.commit()

    try:
        export_email_run(
            db,
            email=email,
            extraction=extraction,
            mailbox_id=mailbox_id,
            mode=mode,
            run_id=run.id,
        )
    except Exception:
        log.exception("intent_pipeline.export_failed email_id=%s", getattr(email, "id", "unknown"))

    try:
        send_auto_reply(
            db,
            email=email,
            extraction=extraction,
            run_id=run.id,
            mailbox_id=mailbox_id,
        )
    except Exception:
        log.exception("intent_pipeline.reply_failed email_id=%s", getattr(email, "id", "unknown"))

    try:
        _move_message_to_intent_folder(db, email, intent_name, mailbox_id, mode)
    except Exception:
        log.exception(
            "intent_pipeline.move_failed email_id=%s intent=%s",
            getattr(email, "id", "unknown"),
            intent_name,
        )

    log.info(
        "intent_pipeline.complete email_id=%s intent=%s confidence_final=%s",
        getattr(email, "id", "unknown"),
        intent_name,
        confidence_final,
    )

    return run
