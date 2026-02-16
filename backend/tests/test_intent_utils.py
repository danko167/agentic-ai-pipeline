import pytest
from unittest.mock import MagicMock

from app.intent.constants import LABEL_PATTERN, LABEL_MAX_CHARS, LABEL_MAX_WORDS
from app.intent.parsing import _normalize_intent_name, _normalize_score, _truncate
from app.intent.prompt import _enforce_short_label
from app.intent.scoring import (
    _score_distribution,
    _top_two,
    _normalized_entropy,
    _pick_top_intent,
    _schema_completeness,
    _validation_pass_rate,
    _final_confidence,
)


class TestParsing:
    def test_normalize_intent_name(self):
        assert _normalize_intent_name("Order Status") == "order_status"
        assert _normalize_intent_name("  delivery  change  ") == "delivery_change"
        assert _normalize_intent_name("") == ""

    def test_normalize_score(self):
        assert _normalize_score(0.5) == 0.5
        assert _normalize_score(100) == 1.0
        assert _normalize_score(50) == 0.5
        assert _normalize_score(1.5) == 0.015  # Treats as percentile: 1.5/100
        assert _normalize_score(-0.1) == 0.0
        assert _normalize_score("invalid") == 0.0

    def test_truncate(self):
        text = "a" * 100
        assert len(_truncate(text, 50)) == 65  # 50 + "... [truncated]"
        assert _truncate(text, 200) == text


class TestPromptHelpers:
    def test_enforce_short_label(self):
        assert _enforce_short_label("order status") == "order status"
        assert _enforce_short_label("ORDER_STATUS") == "order status"
        assert _enforce_short_label("this is way too long for a label") == "this is way"
        assert _enforce_short_label("") == "unknown"
        assert _enforce_short_label("customer_request") == "customer request"


class TestScoring:
    def test_score_distribution(self):
        parsed = {
            "intent_scores": [
                {"intent": "order", "score": 0.7},
                {"intent": "refund", "score": 0.3},
            ]
        }
        dist = _score_distribution(parsed)
        assert len(dist) == 2
        assert dist[0] == ("order", 0.7)
        assert dist[1] == ("refund", 0.3)

    def test_top_two(self):
        dist = [("order", 0.7), ("refund", 0.2), ("cancel", 0.1)]
        top1, top2 = _top_two(dist)
        assert top1 == ("order", 0.7)
        assert top2 == ("refund", 0.2)

    def test_top_two_single(self):
        dist = [("order", 0.7)]
        top1, top2 = _top_two(dist)
        assert top1 == ("order", 0.7)
        assert top2 is None

    def test_top_two_empty(self):
        dist = []
        top1, top2 = _top_two(dist)
        assert top1 is None
        assert top2 is None

    def test_normalized_entropy_peaked(self):
        dist = [("order", 0.95), ("other", 0.05)]
        entropy = _normalized_entropy(dist)
        assert entropy > 0.7  # High entropy = peaked distribution

    def test_normalized_entropy_flat(self):
        dist = [("order", 0.5), ("other", 0.5)]
        entropy = _normalized_entropy(dist)
        assert entropy < 0.5  # Low entropy = flat distribution

    def test_pick_top_intent(self):
        parsed = {
            "intent_scores": [
                {"intent": "order", "score": 0.7},
                {"intent": "refund", "score": 0.3},
            ],
        }
        top = _pick_top_intent(parsed)
        assert top == "order"

    def test_schema_completeness_no_config(self):
        score = _schema_completeness(None, {})
        assert score == 1.0

    def test_schema_completeness_all_fields_present(self):
        field_config = [
            {"name": "order_id", "required": True},
            {"name": "quantity", "required": True},
        ]
        extracted_fields = {"order_id": "123", "quantity": "5"}
        score = _schema_completeness(field_config, extracted_fields)
        assert score == 1.0

    def test_schema_completeness_partial_fields(self):
        field_config = [
            {"name": "order_id", "required": True},
            {"name": "quantity", "required": True},
        ]
        extracted_fields = {"order_id": "123"}
        score = _schema_completeness(field_config, extracted_fields)
        assert score == 0.5

    def test_validation_pass_rate_all_valid(self):
        field_config = [
            {"name": "order_id", "required": True},
            {"name": "quantity", "required": True},
        ]
        extracted_fields = {"order_id": "123", "quantity": "5"}
        rate = _validation_pass_rate(field_config, extracted_fields)
        assert rate == 1.0

    def test_validation_pass_rate_partial_valid(self):
        field_config = [
            {"name": "order_id", "required": True},
            {"name": "quantity", "required": True},
        ]
        extracted_fields = {"order_id": "123"}
        rate = _validation_pass_rate(field_config, extracted_fields)
        assert rate == 0.5

    def test_final_confidence_high_score(self):
        parsed = {
            "intent_scores": [
                {"intent": "order", "score": 0.95},
                {"intent": "other", "score": 0.05},
            ]
        }
        conf_model, conf_final = _final_confidence(
            parsed=parsed,
            field_config=None,
            extracted_fields={},
            known_intent_count=5,
        )
        assert conf_model == 95
        assert conf_final > 50  # Should be reasonably high

    def test_final_confidence_low_score(self):
        parsed = {
            "intent_scores": [
                {"intent": "order", "score": 0.4},
                {"intent": "other", "score": 0.6},
            ]
        }
        conf_model, conf_final = _final_confidence(
            parsed=parsed,
            field_config=None,
            extracted_fields={},
            known_intent_count=2,  # Few intents
        )
        assert conf_model == 60  # Top score is 0.6 (other)
        assert conf_final <= 35  # Should be low due to 'other' intent (-25%) and few known intents (-20%)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
