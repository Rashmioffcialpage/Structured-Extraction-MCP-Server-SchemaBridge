import json
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from extraction import extract_ticket
from gemini_adapter import generate_ticket

ROOT = Path(__file__).resolve().parent

CASES = [
    {
        "name": "nonurgent_billing",
        "ticket_id": "TKT-0101",
        "text": (
            "My invoice includes a duplicate seat charge. "
            "Please remove that charge. No rush."
        ),
        "category": "billing",
        "priority": "low",
        "missing_fields": [],
        "action_present": True,
    },
    {
        "name": "blocked_login",
        "ticket_id": "TKT-0102",
        "text": (
            "Nobody on our team can log in and all work is blocked. "
            "Please restore our account access urgently."
        ),
        "category": "account",
        "priority": "high",
        "missing_fields": [],
        "action_present": True,
    },
    {
        "name": "unspecified_urgency",
        "ticket_id": "TKT-0103",
        "text": (
            "The report download fails on Tuesdays. "
            "Please fix the download feature."
        ),
        "category": "technical",
        "priority": "medium",
        "missing_fields": ["priority"],
        "action_present": True,
    },
    {
        "name": "missing_action",
        "ticket_id": "TKT-0104",
        "text": "This is not urgent: my profile name appears twice.",
        "category": "account",
        "priority": "low",
        "missing_fields": ["requested_action"],
        "action_present": False,
    },
]


def main():
    results = []

    for case in CASES:
        reviews = []
        calls = 0

        def generate(request):
            nonlocal calls
            calls += 1
            return generate_ticket(request)

        started = perf_counter()
        error_type = None
        candidate = None
        outcome = "provider_error"

        try:
            ticket = extract_ticket(
                case["ticket_id"],
                case["text"],
                generate,
                ROOT / "data" / "unused_evaluation_queue.jsonl",
                review_sink=reviews.append,
            )
            candidate = (
                ticket.model_dump() if ticket is not None
                else reviews[0]["candidate"]
            )
            outcome = "accepted" if ticket is not None else "review"
        except RuntimeError as error:
            error_type = type(error).__name__

        expected_outcome = (
            "review" if case["missing_fields"] else "accepted"
        )
        checks = {
            "outcome": outcome == expected_outcome,
            "ticket_id": bool(candidate) and (
                candidate["ticket_id"] == case["ticket_id"]
            ),
            "category": bool(candidate) and (
                candidate["category"] == case["category"]
            ),
            "priority": bool(candidate) and (
                candidate["priority"] == case["priority"]
            ),
            "missing_fields": bool(candidate) and (
                set(candidate["missing_fields"])
                == set(case["missing_fields"])
            ),
            "action_presence": bool(candidate) and (
                (candidate["requested_action"] is not None)
                == case["action_present"]
            ),
        }
        passed = all(checks.values())
        results.append({
            "case": case["name"],
            "passed": passed,
            "checks": checks,
            "outcome": outcome,
            "model_calls": calls,
            "elapsed_ms": round((perf_counter() - started) * 1000, 2),
            "candidate": candidate,
            "error_type": error_type,
        })
        print(f"{'PASS' if passed else 'FAIL'} — {case['name']}")

    report = {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "scope": (
            "Four fictional label/routing checks. Does not measure "
            "summary faithfulness or requested-action correctness."
        ),
        "passed": sum(item["passed"] for item in results),
        "total": len(results),
        "results": results,
    }
    destination = ROOT / "reports" / "extraction_evaluation.json"
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8",
    )
    print(f"\nPassed: {report['passed']}/{report['total']}")
    print("Saved:", destination)

    if report["passed"] != report["total"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
