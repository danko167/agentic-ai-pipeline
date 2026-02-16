import pytest

from app.intent.cleanup import clean_email_text


def test_clean_removes_greeting_line():
    text = "Hi John,\n\nI need help with my order.\nThanks,\nSam"
    cleaned = clean_email_text(text)
    assert cleaned.startswith("I need help with my order.")
    assert "Hi John" not in cleaned


def test_clean_strips_signature_block():
    text = "Please cancel my order.\n\nBest,\nAlex\nCustomer Success"
    cleaned = clean_email_text(text)
    assert cleaned == "Please cancel my order."


def test_clean_strips_kind_regards_signature():
    text = "Please cancel my order.\n\nKind regards\nAlex"
    cleaned = clean_email_text(text)
    assert cleaned == "Please cancel my order."


def test_clean_drops_reply_history_marker():
    text = (
        "Can you update my address?\n\n"
        "-----Original Message-----\n"
        "From: Support\n"
        "Sent: Monday\n"
        "Subject: Re: Update\n\n"
        "> Previous thread\n"
    )
    cleaned = clean_email_text(text)
    assert cleaned == "Can you update my address?"


def test_clean_drops_forwarded_marker():
    text = (
        "Please update my address.\n\n"
        "----- Forwarded message -----\n"
        "From: Support\n"
        "Subject: Fwd: Update\n"
    )
    cleaned = clean_email_text(text)
    assert cleaned == "Please update my address."


def test_clean_drops_quoted_block():
    text = (
        "Here is the info you asked for.\n\n"
        "> On Tue, Bob wrote:\n"
        "> Can you send details?\n"
        "> Thanks\n"
    )
    cleaned = clean_email_text(text)
    assert cleaned == "Here is the info you asked for."


def test_clean_preserves_short_message():
    text = "Refund please"
    cleaned = clean_email_text(text)
    assert cleaned == "Refund please"


def test_clean_strips_inline_greeting_and_signature():
    text = "Hello, I would like to order 10kg apples tomorrow. Best regards, First Last"
    cleaned = clean_email_text(text)
    assert cleaned == "I would like to order 10kg apples tomorrow."


def test_clean_strips_inline_best_without_comma():
    text = "I would like to order 10kg apples for tomorrow 18h.Best"
    cleaned = clean_email_text(text)
    assert cleaned == "I would like to order 10kg apples for tomorrow 18h."


def test_clean_strips_inline_best_regards_no_space_before_name():
    text = "I would like to order 10kg apples for tomorrow 18h.Best regardsFirst Last"
    cleaned = clean_email_text(text)
    assert cleaned == "I would like to order 10kg apples for tomorrow 18h."


def test_clean_strips_inline_thanks_with_name():
    text = "Please cancel my order. Thanks John"
    cleaned = clean_email_text(text)
    assert cleaned == "Please cancel my order."


def test_clean_removes_greeting_with_team():
    text = "Hi team,\nPlease cancel my order."
    cleaned = clean_email_text(text)
    assert cleaned == "Please cancel my order."


def test_clean_drops_forwarded_block_with_headers():
    text = (
        "---------- Forwarded message ---------\n"
        "Šalje: Danko Mihalić <danko.mihalic@gmail.com>\n"
        "Date: čet, 12. velj 2026. u 23:55\n"
        "Subject: order 3893\n"
        "To: <demo@avera-platform.com>\n\n"
        "Hello,\n"
        "I would like to order 10kg apples for tomorrow 18h\n\n"
        "Best regards\n"
        "First Last\n"
    )
    cleaned = clean_email_text(text)
    assert cleaned == "I would like to order 10kg apples for tomorrow 18h"


def test_clean_drops_glued_forwarded_block():
    text = (
        "---------- Forwarded message ---------Šalje: Danko Mihalić <danko.mihalic@gmail.com>"
        "Date: čet, 12. velj 2026. u 23:56Subject: Fwd: order 3893To: <demo@avera-platform.com>"
        "---------- Forwarded message ---------Šalje: Danko Mihalić <danko.mihalic@gmail.com>"
        "Date: čet, 12. velj 2026. u 23:55Subject: order 3893To: <demo@avera-platform.com>"
        "Hello,I would like to order 10kg apples for tomorrow 18hBest regardsFirst Last"
    )
    cleaned = clean_email_text(text)
    assert cleaned == "I would like to order 10kg apples for tomorrow 18h"


def test_clean_drops_forwarded_headers_glued_with_greeting():
    text = (
        "----- Forwarded message ---------\n"
        "Šalje: Danko Mihalić <danko.mihalic@gmail.com>\n"
        "Date: čet, 12. velj 2026. u 23:55\n"
        "Subject: order 3893\n"
        "To: <demo@avera-platform.com>Hello,"
        "I would like to order 10kg apples for tomorrow 18h\n"
    )
    cleaned = clean_email_text(text)
    assert cleaned == "I would like to order 10kg apples for tomorrow 18h"


def test_clean_drops_residual_header_lines_after_forward_marker_removed():
    text = (
        "Šalje: Danko Mihalić <danko.mihalic@gmail.com>\n"
        "Date: čet, 12. velj 2026. u 23:55\n"
        "Subject: order 3893\n"
        "To: <demo@avera-platform.com>Hello,I would like to order 10kg apples for tomorrow 18h"
    )
    cleaned = clean_email_text(text)
    assert cleaned == "I would like to order 10kg apples for tomorrow 18h"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
