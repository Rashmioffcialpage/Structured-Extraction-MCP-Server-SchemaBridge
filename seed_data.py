import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent

TICKETS = [
    {
        "ticket_id": "TKT-0001",
        "text": (
            "I was charged twice for my subscription yesterday. "
            "Please refund the duplicate charge. This is not urgent."
        ),
        "expected": {
            "category": "billing",
            "priority": "low",
            "requested_action": "Refund the duplicate charge.",
            "missing_fields": [],
        },
    },
    {
        "ticket_id": "TKT-0002",
        "text": (
            "Our entire team cannot sign in and work is blocked. "
            "Please restore access urgently."
        ),
        "expected": {
            "category": "account",
            "priority": "high",
            "requested_action": "Restore account access.",
            "missing_fields": [],
        },
    },
    {
        "ticket_id": "TKT-0003",
        "text": "The export button sometimes shows an error.",
        "expected": {
            "category": "technical",
            "priority": "medium",
            "requested_action": None,
            "missing_fields": ["priority", "requested_action"],
        },
    },
]

if __name__ == "__main__":
    destination = ROOT / "data" / "sample_tickets.json"
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(
        json.dumps(TICKETS, indent=2) + "\n",
        encoding="utf-8",
    )
    print("PASS — three fictional tickets created.")
