import pytest
from pydantic import ValidationError

from schemas import TicketExtraction


def valid_ticket():
    return {
        "ticket_id": "TKT-0001",
        "category": "billing",
        "priority": "low",
        "summary": "Customer reports a duplicate subscription charge.",
        "requested_action": "Refund the duplicate charge.",
        "missing_fields": [],
    }


def test_valid_ticket():
    ticket = TicketExtraction.model_validate(valid_ticket())
    assert ticket.category == "billing"


@pytest.mark.parametrize(
    "changes",
    [
        {"unexpected_field": "reject me"},
        {"priority": "critical"},
        {"ticket_id": 123},
        {"requested_action": None},
        {"missing_fields": ["requested_action"]},
    ],
)
def test_invalid_ticket_rejected(changes):
    payload = valid_ticket() | changes
    with pytest.raises(ValidationError):
        TicketExtraction.model_validate(payload)


def test_missing_action_allowed_when_explicitly_marked():
    payload = valid_ticket() | {
        "requested_action": None,
        "missing_fields": ["requested_action"],
    }
    assert TicketExtraction.model_validate(payload).requested_action is None


@pytest.mark.parametrize(
    "changes",
    [
        {"missing_fields": ["priority", "priority"], "priority": "medium"},
        {"missing_fields": ["priority"], "priority": "high"},
        {"missing_fields": ["category"], "category": "billing"},
    ],
)
def test_inconsistent_missing_field_policy_rejected(changes):
    with pytest.raises(ValidationError):
        TicketExtraction.model_validate(valid_ticket() | changes)


def test_unspecified_fields_use_documented_defaults():
    payload = valid_ticket() | {
        "category": "other",
        "priority": "medium",
        "requested_action": None,
        "missing_fields": ["category", "priority", "requested_action"],
    }
    ticket = TicketExtraction.model_validate(payload)
    assert ticket.requested_action is None
