import json

import pytest

from extraction import extract_ticket


def incomplete_response():
    return json.dumps({
        "ticket_id": "TKT-0003",
        "category": "technical",
        "priority": "medium",
        "summary": "The export button intermittently shows an error.",
        "requested_action": None,
        "missing_fields": ["priority", "requested_action"],
    })


def test_incomplete_extraction_routes_to_sink(tmp_path):
    records = []
    queue = tmp_path / "unused.jsonl"

    result = extract_ticket(
        "TKT-0003",
        "The export button sometimes shows an error.",
        lambda _: incomplete_response(),
        queue,
        review_sink=records.append,
    )

    assert result is None
    assert len(records) == 1
    assert records[0]["reason"] == "missing_fields"
    assert records[0]["candidate"]["requested_action"] is None
    assert not queue.exists()


def test_review_storage_failure_propagates_without_regeneration(tmp_path):
    calls = []

    def generate(request):
        calls.append(request)
        return incomplete_response()

    def unavailable_sink(record):
        raise RuntimeError("Injected review storage outage")

    with pytest.raises(RuntimeError, match="review storage outage"):
        extract_ticket(
            "TKT-0003",
            "The export button sometimes shows an error.",
            generate,
            tmp_path / "unused.jsonl",
            review_sink=unavailable_sink,
        )

    assert len(calls) == 1


def test_exhausted_repair_routes_to_sink(tmp_path):
    records = []
    calls = []

    def generate(request):
        calls.append(request)
        return "invalid JSON"

    result = extract_ticket(
        "TKT-0003",
        "Fictional malformed-output test.",
        generate,
        tmp_path / "unused.jsonl",
        review_sink=records.append,
    )

    assert result is None
    assert len(calls) == 2
    assert len(records) == 1
    assert records[0]["reason"] == "repair_exhausted"
    assert records[0]["attempts"] == 2


def test_storage_value_error_is_not_treated_as_model_failure(tmp_path):
    calls = []
    deliveries = []

    def generate(request):
        calls.append(request)
        return incomplete_response()

    def failing_sink(record):
        deliveries.append(record)
        raise ValueError("Injected storage validation failure")

    with pytest.raises(ValueError, match="storage validation failure"):
        extract_ticket(
            "TKT-0003",
            "Fictional ticket.",
            generate,
            tmp_path / "unused.jsonl",
            review_sink=failing_sink,
        )

    assert len(calls) == 1
    assert len(deliveries) == 1
