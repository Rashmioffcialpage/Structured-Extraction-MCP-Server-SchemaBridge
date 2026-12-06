import json

import pytest

from extraction import extract_ticket


def payload(**changes):
    return json.dumps({
        "ticket_id": "TKT-0001",
        "category": "billing",
        "priority": "low",
        "summary": "Customer reports a duplicate subscription charge.",
        "requested_action": "Refund the duplicate charge.",
        "missing_fields": [],
    } | changes)


def test_valid_first_response(tmp_path):
    queue = tmp_path / "queue.jsonl"
    result = extract_ticket(
        "TKT-0001", "Fictional ticket", lambda _: payload(), queue,
    )
    assert result is not None
    assert not queue.exists()


def test_invalid_response_corrected_once(tmp_path):
    requests = []
    responses = iter(["not JSON", payload()])

    def generate(request):
        requests.append(request)
        return next(responses)

    result = extract_ticket(
        "TKT-0001", "Fictional ticket", generate,
        tmp_path / "queue.jsonl",
    )
    assert result is not None
    assert len(requests) == 2
    assert requests[1]["previous_errors"]


def test_exhausted_repair_queued(tmp_path):
    queue = tmp_path / "queue.jsonl"
    calls = []

    def generate(request):
        calls.append(request)
        return payload(ticket_id="TKT-9999")

    assert extract_ticket(
        "TKT-0001", "Fictional ticket", generate, queue,
    ) is None
    assert len(calls) == 2
    record = json.loads(queue.read_text())
    assert record["reason"] == "repair_exhausted"
    assert record["review_status"] == "pending"


def test_missing_action_queued_without_guessing(tmp_path):
    queue = tmp_path / "queue.jsonl"
    result = extract_ticket(
        "TKT-0001", "Fictional ticket",
        lambda _: payload(
            requested_action=None,
            missing_fields=["requested_action"],
        ),
        queue,
    )
    assert result is None
    record = json.loads(queue.read_text())
    assert record["reason"] == "missing_fields"
    assert record["attempts"] == 1
    assert record["candidate"]["requested_action"] is None


def test_provider_error_propagates_without_schema_retry(tmp_path):
    calls = []

    def generate(request):
        calls.append(request)
        raise RuntimeError("Injected provider outage")

    with pytest.raises(RuntimeError, match="Injected provider outage"):
        extract_ticket(
            "TKT-0001", "Fictional ticket", generate,
            tmp_path / "queue.jsonl",
        )
    assert len(calls) == 1
