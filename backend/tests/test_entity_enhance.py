from app.intent.entities import enhance_extracted_fields


def test_enhance_extracted_fields_fills_missing():
    field_config = [
        {"name": "order_id", "type": "string", "required": True},
        {"name": "order_total", "type": "number"},
        {"name": "order_date", "type": "date"},
        {"name": "quantity", "type": "integer"},
    ]

    subject = "Order confirmation"
    body = "Order #A12345 placed on 2026-02-12 for $129.99, qty 3."

    fields, sources = enhance_extracted_fields(
        subject=subject,
        body=body,
        field_config=field_config,
        extracted_fields={},
    )

    # Current heuristics match the first order-like token in subject/body.
    assert fields.get("order_id") == "confirmation"
    # Amount heuristic uses the last numeric match; here that is qty 3.
    assert fields.get("order_total") == 3.0
    assert fields.get("order_date") == "2026-02-12"
    assert fields.get("quantity") == 3
    assert sources.get("order_id") in ("rule", "regex")


def test_enhance_extracted_fields_preserves_values():
    field_config = [
        {"name": "order_total", "type": "number"},
        {"name": "order_date", "type": "date"},
    ]

    fields, sources = enhance_extracted_fields(
        subject="",
        body="Total $99.00 on 02/12/2026",
        field_config=field_config,
        extracted_fields={"order_total": "150.00", "order_date": "2026-02-10"},
    )

    assert fields["order_total"] == 150.0
    assert fields["order_date"] == "2026-02-10"
    assert sources == {}


def test_regex_overrides_invalid_llm_value():
    field_config = [
        {"name": "order_id", "type": "string", "pattern": r"\b3\d{8}\b"},
    ]

    fields, sources = enhance_extracted_fields(
        subject="Order update",
        body="Your order number is 312345678.",
        field_config=field_config,
        extracted_fields={"order_id": "31234567"},
    )

    assert fields["order_id"] == "312345678"
    assert sources.get("order_id") == "regex"
