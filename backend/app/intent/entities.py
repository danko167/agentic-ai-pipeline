import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from typing import Any

from app.core.config import settings


_ORDER_ID_RE = re.compile(
    r"\b(?:order|ord|invoice|inv|reference|ref|ticket|case)[\s:#-]*([A-Z0-9-]{4,})\b",
    re.IGNORECASE,
)
_ORDER_HASH_RE = re.compile(r"\B#([A-Z0-9-]{4,})\b")

_AMOUNT_RE = re.compile(
    r"(?:(?:\$|USD|EUR|GBP)\s*)?(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)\s*(?:USD|EUR|GBP|\$)?",
    re.IGNORECASE,
)

_QUANTITY_RE = re.compile(r"\b(?:qty|quantity|qty\.)\s*[:#]?\s*(\d{1,6})\b", re.IGNORECASE)

_ISO_DATE_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_SLASH_DATE_RE = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b")
_MONTH_NAME_RE = re.compile(
    r"\b(Jan|January|Feb|February|Mar|March|Apr|April|May|Jun|June|Jul|July|Aug|August|Sep|September|Oct|October|Nov|November|Dec|December)\s+(\d{1,2})(?:,)?\s+(\d{4})\b",
    re.IGNORECASE,
)
_MONTH_NAME_RE_REV = re.compile(
    r"\b(\d{1,2})\s+(Jan|January|Feb|February|Mar|March|Apr|April|May|Jun|June|Jul|July|Aug|August|Sep|September|Oct|October|Nov|November|Dec|December)\s+(\d{4})\b",
    re.IGNORECASE,
)

_MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

_WEEKDAYS = {
    "monday": 0,
    "mon": 0,
    "tuesday": 1,
    "tue": 1,
    "wednesday": 2,
    "wed": 2,
    "thursday": 3,
    "thu": 3,
    "friday": 4,
    "fri": 4,
    "saturday": 5,
    "sat": 5,
    "sunday": 6,
    "sun": 6,
}


def _has_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    return True


def _coerce_number(value: Any, int_only: bool = False) -> tuple[bool, int | float | None]:
    if value is None:
        return False, None

    if isinstance(value, (int, float)):
        return True, int(value) if int_only else float(value)

    if isinstance(value, str):
        cleaned = value.replace(",", "").strip()
        if not cleaned:
            return False, None
        try:
            num = float(cleaned)
            return True, int(round(num)) if int_only else num
        except ValueError:
            return False, None

    return False, None


def _coerce_date(value: Any) -> tuple[bool, str | None]:
    if value is None:
        return False, None

    if isinstance(value, datetime):
        return True, value.date().isoformat()

    if isinstance(value, str):
        parsed = _find_date(value)
        if parsed:
            return True, parsed
        natural = _parse_natural_date(value)
        if natural:
            return True, natural

    return False, None


def _coerce_for_field_type(value: Any, field_type: str) -> tuple[bool, Any | None]:
    if field_type in ("number", "float", "decimal"):
        return _coerce_number(value)
    if field_type in ("integer", "int"):
        return _coerce_number(value, int_only=True)
    if field_type in ("date", "datetime"):
        ok, parsed = _coerce_date(value)
        if ok and parsed is not None:
            return True, parsed
        return False, None

    if value is None:
        return False, None
    if isinstance(value, str):
        cleaned = value.strip()
        return (True, cleaned) if cleaned else (False, None)
    return True, value


def _find_order_id(text: str) -> str | None:
    if not text:
        return None

    match = _ORDER_ID_RE.search(text)
    if match:
        return match.group(1)

    match = _ORDER_HASH_RE.search(text)
    if match:
        return match.group(1)

    return None


def _find_amount(text: str) -> float | None:
    if not text:
        return None

    matches = list(_AMOUNT_RE.finditer(text))
    if not matches:
        return None

    # Prefer the last match to capture totals often listed at the end.
    for match in reversed(matches):
        raw = match.group(1)
        ok, value = _coerce_number(raw)
        if ok and value is not None:
            return float(value)

    return None


def _find_quantity(text: str) -> int | None:
    if not text:
        return None

    match = _QUANTITY_RE.search(text)
    if match:
        ok, value = _coerce_number(match.group(1), int_only=True)
        if ok and value is not None:
            return int(value)

    return None


def _date_from_parts(year: int, month: int, day: int) -> str | None:
    try:
        return datetime(year, month, day).date().isoformat()
    except ValueError:
        return None


def _find_date(text: str) -> str | None:
    if not text:
        return None

    match = _ISO_DATE_RE.search(text)
    if match:
        return _date_from_parts(int(match.group(1)), int(match.group(2)), int(match.group(3)))

    match = _MONTH_NAME_RE.search(text)
    if match:
        month = _MONTHS.get(match.group(1).lower())
        if month:
            return _date_from_parts(int(match.group(3)), month, int(match.group(2)))

    match = _MONTH_NAME_RE_REV.search(text)
    if match:
        month = _MONTHS.get(match.group(2).lower())
        if month:
            return _date_from_parts(int(match.group(3)), month, int(match.group(1)))

    match = _SLASH_DATE_RE.search(text)
    if match:
        first = int(match.group(1))
        second = int(match.group(2))
        year = int(match.group(3))
        if year < 100:
            year += 2000

        # Heuristic: if first > 12, treat as day/month.
        if first > 12:
            return _date_from_parts(year, second, first)
        if second > 12:
            return _date_from_parts(year, first, second)

        # Default to month/day for ambiguous cases.
        return _date_from_parts(year, first, second)

    return None


def _parse_natural_date(text: str) -> str | None:
    if not text:
        return None

    value = text.strip().lower()
    if not value:
        return None

    tz_name = settings.APP_TIMEZONE or "UTC"
    try:
        tz = ZoneInfo(tz_name)
        today = datetime.now(tz=tz).date()
    except Exception:
        today = datetime.now(timezone.utc).date()

    if value in ("today", "tonight"):
        return today.isoformat()
    if value == "tomorrow":
        return (today + timedelta(days=1)).isoformat()
    if value in ("yesterday",):
        return (today - timedelta(days=1)).isoformat()

    match = re.search(r"\bin\s+(\d{1,3})\s+days\b", value)
    if match:
        return (today + timedelta(days=int(match.group(1)))).isoformat()

    if value in ("next week", "in a week"):
        return (today + timedelta(days=7)).isoformat()

    if value.startswith("next "):
        weekday = _WEEKDAYS.get(value.replace("next ", "", 1).strip())
        if weekday is not None:
            delta = (weekday - today.weekday()) % 7
            delta = 7 if delta == 0 else delta
            return (today + timedelta(days=delta)).isoformat()

    if value.startswith("this "):
        weekday = _WEEKDAYS.get(value.replace("this ", "", 1).strip())
        if weekday is not None:
            delta = (weekday - today.weekday()) % 7
            return (today + timedelta(days=delta)).isoformat()

    weekday = _WEEKDAYS.get(value)
    if weekday is not None:
        delta = (weekday - today.weekday()) % 7
        delta = 7 if delta == 0 else delta
        return (today + timedelta(days=delta)).isoformat()

    return None


def _guess_field_kind(name: str, field_type: str, description: str) -> str | None:
    raw = " ".join([name or "", field_type or "", description or ""]).lower()

    if "date" in raw or "when" in raw:
        return "date"

    if any(key in raw for key in ("qty", "quantity", "count", "items")):
        return "quantity"

    if any(key in raw for key in ("amount", "total", "price", "cost", "value")):
        return "amount"

    if any(key in raw for key in ("order", "invoice", "ticket", "case", "ref", "id", "number", "no")):
        return "order_id"

    return None


def _try_pattern(field: dict, text: str) -> str | None:
    pattern = field.get("pattern") or field.get("regex")
    if not isinstance(pattern, str) or not pattern.strip():
        return None

    try:
        compiled = re.compile(pattern)
    except re.error:
        return None

    match = compiled.search(text)
    if not match:
        return None

    return match.group(1) if match.groups() else match.group(0)


def _pattern_compiled(field: dict) -> re.Pattern | None:
    pattern = field.get("pattern") or field.get("regex")
    if not isinstance(pattern, str) or not pattern.strip():
        return None
    try:
        return re.compile(pattern)
    except re.error:
        return None


def _matches_pattern(value: Any, pattern: re.Pattern) -> bool:
    if value is None:
        return False
    return bool(pattern.search(str(value)))


def enhance_extracted_fields(
    subject: str,
    body: str,
    field_config: list[dict] | None,
    extracted_fields: dict | None,
) -> tuple[dict, dict]:
    if not field_config:
        return extracted_fields or {}, {}

    fields: dict = extracted_fields.copy() if isinstance(extracted_fields, dict) else {}
    sources: dict[str, str] = {}
    text = "\n".join([subject or "", body or ""]).strip()

    for field in field_config:
        if not isinstance(field, dict):
            continue

        name = (field.get("name") or "").strip()
        if not name:
            continue

        current = fields.get(name)
        field_type = str(field.get("type") or "").strip().lower()
        description = str(field.get("description") or "").strip()
        pattern = _pattern_compiled(field)
        current_invalid = False

        if _has_value(current):
            if pattern and not _matches_pattern(current, pattern):
                current_invalid = True
            else:
                ok, value = _coerce_for_field_type(current, field_type)
                if ok and value is not None:
                    fields[name] = value
                    continue
                current_invalid = True

        if current_invalid:
            fields.pop(name, None)

        if pattern:
            pattern_match = _try_pattern(field, text)
            if pattern_match is not None:
                ok, value = _coerce_for_field_type(pattern_match, field_type)
                if ok and value is not None:
                    fields[name] = value
                    sources[name] = "regex"
            continue

        kind = _guess_field_kind(name, field_type, description)
        if kind == "order_id":
            value = _find_order_id(text)
        elif kind == "amount":
            value = _find_amount(text)
        elif kind == "quantity":
            value = _find_quantity(text)
        elif kind == "date":
            value = _find_date(text)
        else:
            value = None

        if value is not None:
            ok, coerced = _coerce_for_field_type(value, field_type)
            if ok and coerced is not None:
                fields[name] = coerced
                sources[name] = "rule"

    return fields, sources
