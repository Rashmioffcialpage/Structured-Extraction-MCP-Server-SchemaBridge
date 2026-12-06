import json
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

from extraction import extract_ticket
from storage import insert_review

ROOT = Path(__file__).resolve().parent


def main():
    load_dotenv(ROOT / ".env")

    response = json.dumps({
        "ticket_id": "TKT-9002",
        "category": "technical",
        "priority": "medium",
        "summary": "Fictional export button intermittently shows an error.",
        "requested_action": None,
        "missing_fields": ["priority", "requested_action"],
    })

    with psycopg.connect(
        os.environ["INGESTOR_DATABASE_URL"],
        connect_timeout=5,
    ) as connection:
        result = extract_ticket(
            "TKT-9002",
            "Fictional export button sometimes shows an error.",
            lambda _: response,
            ROOT / "data" / "unused_review_check.jsonl",
            review_sink=lambda record: insert_review(connection, record),
        )
        assert result is None

    print("PASS — incomplete extraction committed to the review queue.")


if __name__ == "__main__":
    try:
        main()
    except psycopg.Error as error:
        raise SystemExit(
            f"Review delivery failed: {type(error).__name__}"
        ) from None
