import pytest
from pydantic import ValidationError

from review_schemas import ReviewDecision


def corrected_ticket():
    return {
        "ticket_id": "TKT-0003",
        "category": "technical",
        "priority": "medium",
        "summary": "Fictional export feature intermittently fails.",
        "requested_action": "Investigate the export failure.",
        "missing_fields": [],
    }


def decision(**changes):
    return {
        "review_id": 1,
        "decision": "approve",
        "reviewer": "local-operator",
        "reason": "Clarified the requested action with the submitter.",
        "corrected_ticket": corrected_ticket(),
    } | changes


def test_complete_approval_allowed():
    result = ReviewDecision.model_validate(decision())
    assert result.decision == "approve"


def test_rejection_allowed_without_corrected_ticket():
    result = ReviewDecision.model_validate(decision(
        decision="reject",
        corrected_ticket=None,
        reason="Insufficient source information to resolve this ticket.",
    ))
    assert result.decision == "reject"


@pytest.mark.parametrize(
    "changes",
    [
        {"corrected_ticket": None},
        {"review_id": 0},
        {"review_id": True},
        {"reviewer": "   "},
        {"reason": "     "},
        {"decision": "reject"},
        {"unexpected": "not allowed"},
        {"corrected_ticket": corrected_ticket() | {
            "requested_action": None,
            "missing_fields": ["requested_action"],
        }},
    ],
)
def test_invalid_decision_rejected(changes):
    with pytest.raises(ValidationError):
        ReviewDecision.model_validate(decision(**changes))
