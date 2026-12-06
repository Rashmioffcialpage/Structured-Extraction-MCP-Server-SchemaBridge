import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.errors import InsufficientPrivilege

ROOT = Path(__file__).resolve().parent


def expect_denied(connection, statement):
    try:
        with connection.transaction():
            connection.execute(statement)
    except InsufficientPrivilege:
        return
    raise AssertionError("A forbidden operation was allowed.")


def main():
    load_dotenv(ROOT / ".env")

    with psycopg.connect(
        os.environ["READER_DATABASE_URL"], connect_timeout=5,
    ) as reader:
        assert reader.execute(
            "SELECT current_user"
        ).fetchone()[0] == "bridge_reader_app"

        reader.execute("SELECT ticket_id FROM bridge.tickets LIMIT 1")
        expect_denied(reader, "SELECT source_text FROM bridge.review_queue")
        expect_denied(reader, "DELETE FROM bridge.tickets WHERE false")
        expect_denied(reader, "CREATE TABLE bridge.forbidden_test (id int)")
        print("PASS — reader connects and forbidden operations are denied.")

    with psycopg.connect(
        os.environ["INGESTOR_DATABASE_URL"], connect_timeout=5,
    ) as ingestor:
        assert ingestor.execute(
            "SELECT current_user"
        ).fetchone()[0] == "bridge_ingestor_app"

        expect_denied(ingestor, "SELECT ticket_id FROM bridge.tickets")
        expect_denied(
            ingestor,
            "UPDATE bridge.tickets SET priority = 'high' WHERE false",
        )
        expect_denied(ingestor, "DELETE FROM bridge.review_queue WHERE false")

        # Insert a review item, then roll back this entire connection.
        ingestor.execute(
            """
            INSERT INTO bridge.review_queue
                (ticket_id, source_text, reason, attempts)
            VALUES (%s, %s, %s, %s)
            """,
            (
                "TKT-9999",
                "Fictional Python permission check.",
                "repair_exhausted",
                2,
            ),
        )
        ingestor.rollback()
        print("PASS — ingestor can insert; read/update/delete are denied.")

    print("PASS — restricted Python database connections verified.")


if __name__ == "__main__":
    try:
        main()
    except psycopg.Error as error:
        # Avoid displaying connection strings or passwords.
        raise SystemExit(
            f"Database check failed: {type(error).__name__}"
        ) from None
