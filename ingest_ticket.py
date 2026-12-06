import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

from extraction import extract_ticket
from gemini_adapter import generate_ticket
from storage import insert_review, insert_ticket

ROOT = Path(__file__).resolve().parent


def ingest(ticket_id: str, text: str) -> str:
    import re

    if not isinstance(ticket_id, str) or not re.fullmatch(
        r"TKT-[0-9]{4}", ticket_id
    ):
        raise ValueError("ticket_id must match TKT- followed by four digits.")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Ticket text must not be empty.")
    if len(text) > 20000:
        raise ValueError("Ticket text exceeds the 20,000-character limit.")

    load_dotenv(ROOT / ".env")
    reviews = []

    # Finish model work before opening the database transaction.
    ticket = extract_ticket(
        ticket_id,
        text,
        generate_ticket,
        ROOT / "data" / "unused_ingestion_queue.jsonl",
        review_sink=reviews.append,
    )

    if ticket is None and len(reviews) != 1:
        raise RuntimeError("Expected exactly one review record.")

    with psycopg.connect(
        os.environ["INGESTOR_DATABASE_URL"], connect_timeout=5,
    ) as connection:
        if ticket is not None:
            insert_ticket(connection, ticket)
        else:
            insert_review(connection, reviews[0])

    return "stored" if ticket is not None else "queued_for_review"


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--ticket-id", required=True)
    parser.add_argument("--text", required=True)
    args = parser.parse_args()

    try:
        outcome = ingest(args.ticket_id, args.text)
    except psycopg.Error as error:
        raise SystemExit(
            f"Database write failed: {type(error).__name__}. "
            "Ingestion was not confirmed."
        ) from None
    except (RuntimeError, ValueError) as error:
        raise SystemExit(str(error)) from None

    print("Outcome:", outcome)
