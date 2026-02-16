import math

from app.intent.parsing import _normalize_intent_name, _normalize_score
from app.intent.prompt import _enforce_short_label


def _score_distribution(parsed: dict) -> list[tuple[str, float]]:
    items = parsed.get("intent_scores")

    dist: list[tuple[str, float]] = []
    if isinstance(items, list):
        for item in items:
            if not isinstance(item, dict):
                continue
            intent = str(item.get("intent") or "").strip()
            if not intent:
                continue
            dist.append((intent, _normalize_score(item.get("score"))))
        return dist

    # Backward compat (older payloads)
    top_intent = str(parsed.get("intent_name") or "").strip()
    top_conf = _normalize_score(parsed.get("confidence"))
    if top_intent:
        dist.append((top_intent, top_conf))

    alts = parsed.get("alternatives") or []
    if isinstance(alts, list):
        for item in alts:
            if not isinstance(item, dict):
                continue
            intent = str(item.get("intent") or "").strip()
            if not intent:
                continue
            dist.append((intent, _normalize_score(item.get("score"))))

    return dist


def _top_two(dist: list[tuple[str, float]]) -> tuple[tuple[str, float] | None, tuple[str, float] | None]:
    if not dist:
        return None, None
    dist_sorted = sorted(dist, key=lambda x: x[1], reverse=True)
    top1 = dist_sorted[0]
    top2 = dist_sorted[1] if len(dist_sorted) > 1 else None
    return top1, top2


def _normalized_entropy(dist: list[tuple[str, float]]) -> float:
    """
    1 - normalized entropy, in [0,1].
    Higher = more peaked distribution.
    """
    if len(dist) < 2:
        return 0.0

    scores = [max(0.0, float(s)) for _, s in dist]
    total = sum(scores)
    if total <= 0:
        return 0.0

    pn = [s / total for s in scores]
    h = -sum(p * math.log(p + 1e-12) for p in pn)
    h_max = math.log(len(pn))
    if h_max <= 0:
        return 0.0

    norm_h = h / h_max
    return max(0.0, min(1.0, 1.0 - norm_h))


def _pick_top_intent(parsed: dict) -> str:
    dist = _score_distribution(parsed)
    top1, _ = _top_two(dist)
    if top1 and top1[0]:
        return str(top1[0]).strip()
    return str(parsed.get("intent_name") or "").strip()


def _schema_completeness(field_config: list[dict] | None, extracted_fields: dict) -> float:
    if not field_config:
        return 1.0

    required_fields = [
        field.get("name")
        for field in field_config
        if isinstance(field, dict) and field.get("required")
    ]

    required_fields = [name for name in required_fields if isinstance(name, str) and name.strip()]
    if not required_fields:
        return 1.0

    present = 0
    for name in required_fields:
        value = extracted_fields.get(name)
        if isinstance(value, str):
            value = value.strip()
        if value not in (None, ""):
            present += 1

    return present / max(1, len(required_fields))


def _validation_pass_rate(field_config: list[dict] | None, extracted_fields: dict) -> float:
    if not field_config:
        return 1.0

    checks = 0
    passed = 0
    for field in field_config:
        if not isinstance(field, dict):
            continue

        name = field.get("name")
        if not isinstance(name, str) or not name.strip():
            continue

        if field.get("required"):
            checks += 1
            value = extracted_fields.get(name)
            if isinstance(value, str):
                value = value.strip()
            if value not in (None, ""):
                passed += 1

    if checks == 0:
        return 1.0

    return passed / checks


def _final_confidence(
    parsed: dict,
    field_config: list[dict] | None,
    extracted_fields: dict,
    known_intent_count: int,
    rule_risk_weight: float = 1.0,
) -> tuple[int, int]:
    dist = _score_distribution(parsed)
    top1, top2 = _top_two(dist)

    p1 = top1[1] if top1 else 0.0
    p2 = top2[1] if top2 else 0.0
    margin = max(0.0, min(1.0, p1 - p2))
    peaked = _normalized_entropy(dist)

    if field_config:
        schema_score = _schema_completeness(field_config, extracted_fields)
        validation_score = _validation_pass_rate(field_config, extracted_fields)
    else:
        schema_score = 1.0
        validation_score = 1.0

    top_intent = (top1[0] if top1 else "").strip().lower()
    is_other = _normalize_intent_name(top_intent) == "other"

    if known_intent_count == 0 and p1 <= 0.01:
        fallback_intent = (parsed.get("new_intent_name") or parsed.get("intent_name") or "").strip()
        if _normalize_intent_name(fallback_intent) not in ("", "unknown"):
            p1 = 0.85
            margin = 0.85
            peaked = 1.0

    base = max(
        p1,
        0.70 * p1 + 0.20 * margin + 0.10 * peaked,
    )
    base = base * (0.90 + 0.05 * schema_score + 0.05 * validation_score)

    # Boost clear wins to avoid overly conservative scores.
    if p1 >= 0.80 and margin >= 0.15:
        base = max(base, 0.85)

    # Calibrate toward higher confidence when evidence is strong.
    base = 1.0 - (1.0 - max(0.0, min(1.0, base))) ** 1.6

    only_other = len(dist) == 1 and _normalize_intent_name(dist[0][0]) == "other"
    no_known_intents = known_intent_count == 0

    if not (only_other or no_known_intents):
        if is_other:
            base -= 0.25

        if known_intent_count < 3:
            base -= 0.20
        elif known_intent_count < 5:
            base -= 0.10

        if parsed.get("create_new_intent"):
            base -= 0.10

    base = max(0.0, min(1.0, base))
    final = max(0.0, min(1.0, base * max(0.0, rule_risk_weight)))

    return int(round(p1 * 100)), int(round(final * 100))


def _fallback_intent_name(parsed: dict) -> str:
    """
    v6: Prefer new_intent_name (short label). Do NOT derive from description.
    """
    candidate = (parsed.get("new_intent_name") or "").strip()
    candidate = _enforce_short_label(candidate)
    if candidate and candidate != "unknown":
        return _normalize_intent_name(candidate)
    return "unknown"
