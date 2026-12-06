import pytest

import ingest_ticket


@pytest.mark.parametrize(
    "ticket_id,text",
    [
        ("bad-id", "Fictional ticket"),
        ("TKT-0001", ""),
        ("TKT-0001", "   "),
        ("TKT-0001", "x" * 20001),
        (123, "Fictional ticket"),
        ("TKT-0001", None),
    ],
)
def test_invalid_input_rejected_before_extraction(monkeypatch, ticket_id, text):
    def unexpected_call(*args, **kwargs):
        pytest.fail("Invalid input reached extraction.")

    monkeypatch.setattr(ingest_ticket, "extract_ticket", unexpected_call)

    with pytest.raises(ValueError):
        ingest_ticket.ingest(ticket_id, text)
