import pytest

from schemas import TicketExtraction
from storage import insert_ticket, list_tickets


class FakeConnection:
    def __init__(self):
        self.calls = []

    def execute(self, statement, parameters):
        self.calls.append((statement, parameters))


def ticket(**changes):
    return TicketExtraction.model_validate({
        "ticket_id": "TKT-0001",
        "category": "billing",
        "priority": "low",
        "summary": "Customer reports a duplicate subscription charge.",
        "requested_action": "Refund the duplicate charge.",
        "missing_fields": [],
    } | changes)


def test_insert_uses_parameters_for_untrusted_text():
    connection = FakeConnection()
    summary = "Customer text: '; DROP TABLE bridge.tickets; --"
    insert_ticket(connection, ticket(summary=summary))
    statement, parameters = connection.calls[0]
    assert summary not in statement
    assert parameters[3] == summary


def test_incomplete_ticket_never_reaches_database():
    connection = FakeConnection()
    with pytest.raises(ValueError, match="human review"):
        insert_ticket(connection, ticket(
            requested_action=None,
            missing_fields=["requested_action"],
        ))
    assert connection.calls == []


@pytest.mark.parametrize("limit", [0, 101, True, "20", 1.5])
def test_invalid_read_limit_rejected_before_database_access(limit):
    with pytest.raises(ValueError, match="limit"):
        list_tickets(None, limit=limit)
