import pytest

from app.intent.client import _extract_usage


def test_extract_usage_chat_completion_shape():
    data = {"usage": {"prompt_tokens": 12, "completion_tokens": 34, "total_tokens": 46}}
    usage = _extract_usage(data)
    assert usage["prompt_tokens"] == 12
    assert usage["completion_tokens"] == 34
    assert usage["total_tokens"] == 46


def test_extract_usage_responses_shape():
    data = {"usage": {"input_tokens": 9, "output_tokens": 5}}
    usage = _extract_usage(data)
    assert usage["prompt_tokens"] == 9
    assert usage["completion_tokens"] == 5
    assert usage["total_tokens"] == 14


def test_extract_usage_missing():
    usage = _extract_usage({})
    assert usage["prompt_tokens"] == 0
    assert usage["completion_tokens"] == 0
    assert usage["total_tokens"] == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
