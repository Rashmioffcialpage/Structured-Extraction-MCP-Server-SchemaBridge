import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.errors import UniqueViolation

from schemas import TicketExtraction
from storage import insert_ticket, list_tickets

ROOT = Path(__file__).resolve().parent


def main():
    load_dotenv(ROOT / ".env")

    ticket = TicketExtraction.model_validate({
        "ticket_id": "TKT-9001",
        "category": "billing",
        "priority": "low",
        "summary": "Fictional customer reports a duplicate subscription charge.",
        "requested_action": "Review the fictional duplicate charge.",
        "missing_fields": [],
    })

    with psycopg.connect(
        os.environ["INGESTOR_DATABASE_URL"], connect_timeout=5,
    ) as connection:
        try:
            with connection.transaction():
                insert_ticket(connection, ticket)
            print("PASS — fictional ticket inserted.")
        except UniqueViolation:
            print("Ticket TKT-9001 already exists; preserved unchanged.")

    with psycopg.connect(
        os.environ["READER_DATABASE_URL"], connect_timeout=5,
    ) as connection:
        rows = list_tickets(connection, limit=100)
        matches = [
            row for row in rows if row["ticket_id"] == ticket.ticket_id
        ]
        assert len(matches) == 1, "Test ticket not found in latest 100 records."
        row = matches[0]
        for field in (
            "category", "priority", "summary", "requested_action",
        ):
            assert row[field] == getattr(ticket, field), (
                f"Stored {field} differs from expected value."
            )
        print("PASS — reader retrieved matching validated ticket.")
        print("Ticket:", row["ticket_id"])
        print("Category:", row["category"])
        print("Priority:", row["priority"])


if __name__ == "__main__":
    try:
        main()
    except psycopg.Error as error:
        raise SystemExit(
            f"Storage check failed: {type(error).__name__}"
        ) from None
