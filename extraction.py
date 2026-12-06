import json
from pathlib import Path
from typing import Callable

from pydantic import ValidationError

from schemas import TicketExtraction


def extract_ticket(
    ticket_id: str,
    text: str,
    generate: Callable[[dict], str],
    dead_letter_path: Path,
    *,
    review_sink: Callable[[dict], None] | None = None,
) -> TicketExtraction | None:
    def route_review(path, ticket_id, text, reason, attempts, candidate, errors):
        if review_sink is None:
            _dead_letter(
                path, ticket_id, text, reason, attempts, candidate, errors,
            )
        else:
            review_sink({
                "ticket_id": ticket_id,
                "source_text": text,
                "reason": reason,
                "attempts": attempts,
                "candidate": candidate,
                "errors": errors,
                "review_status": "pending",
            })

    errors = []

    for attempt in range(1, 3):
        request = {
            "ticket_id": ticket_id,
            "text": text,
            "schema": TicketExtraction.model_json_schema(),
            "policy": {
                "unspecified_category": "other",
                "unspecified_priority": "medium",
                "unspecified_action": None,
                "mark_unspecified_fields": True,
            },
            "attempt": attempt,
            "previous_errors": list(errors),
        }

        # Provider failures propagate; they are not schema repair attempts.
        raw = generate(request)
        try:
            ticket = TicketExtraction.model_validate_json(raw)
            if ticket.ticket_id != ticket_id:
                raise ValueError("Returned ticket_id differs from input.")
        except (ValidationError, ValueError):
            errors.append("Invalid schema or mismatched ticket_id.")
            continue

        # Storage failures must propagate, never trigger model repair.
        if ticket.missing_fields:
            route_review(
                dead_letter_path, ticket_id, text,
                "missing_fields", attempt,
                ticket.model_dump(), [],
            )
            return None
        return ticket

    route_review(
        dead_letter_path, ticket_id, text,
        "repair_exhausted", 2, None, errors,
    )
    return None


def _dead_letter(path, ticket_id, text, reason, attempts, candidate, errors):
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "ticket_id": ticket_id,
        "source_text": text,
        "reason": reason,
        "attempts": attempts,
        "candidate": candidate,
        "errors": errors,
        "review_status": "pending",
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")
