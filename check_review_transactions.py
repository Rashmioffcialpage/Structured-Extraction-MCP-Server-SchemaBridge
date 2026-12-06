from pathlib import Path

import psycopg
from dotenv import dotenv_values
from psycopg.errors import UniqueViolation

from review_schemas import ReviewDecision
from review_service import apply_review


def main():
    settings = dotenv_values(Path(__file__).resolve().parent / ".env")
    connection = psycopg.connect(
        host="127.0.0.1", port=5434,
        dbname="schemabridge", user="schemabridge_admin",
        password=settings["POSTGRES_PASSWORD"],
        connect_timeout=5,
    )

    try:
        # Find unused fixture IDs without changing existing records.
        ids = [
            row[0] for row in connection.execute("""
                SELECT 'TKT-' || lpad(n::text, 4, '0') AS ticket_id
                FROM generate_series(8000, 8999) AS n
                WHERE NOT EXISTS (
                    SELECT 1 FROM bridge.tickets
                    WHERE ticket_id = 'TKT-' || lpad(n::text, 4, '0')
                )
                AND NOT EXISTS (
                    SELECT 1 FROM bridge.review_queue
                    WHERE ticket_id = 'TKT-' || lpad(n::text, 4, '0')
                )
                LIMIT 3
            """).fetchall()
        ]
        assert len(ids) == 3, "Not enough unused fixture IDs."

        def queue(ticket_id):
            return connection.execute(
                """
                INSERT INTO bridge.review_queue
                    (ticket_id, source_text, reason, attempts)
                VALUES (%s, %s, 'repair_exhausted', 2)
                RETURNING id
                """,
                (ticket_id, "Fictional transaction test."),
            ).fetchone()[0]

        approved_id = queue(ids[0])
        rejected_id = queue(ids[1])
        mismatch_id = queue(ids[2])
        duplicate_id = queue(ids[0])

        def decision(review_id, ticket_id=None, action="approve"):
            corrected = None if action == "reject" else {
                "ticket_id": ticket_id,
                "category": "technical",
                "priority": "medium",
                "summary": "Fictional export failure for transaction testing.",
                "requested_action": "Investigate the fictional export failure.",
                "missing_fields": [],
            }
            return ReviewDecision.model_validate({
                "review_id": review_id,
                "decision": action,
                "reviewer": "transaction-check",
                "reason": "Fictional automated transaction verification.",
                "corrected_ticket": corrected,
            })

        connection.execute("SET LOCAL ROLE bridge_reviewer")

        approval = decision(approved_id, ids[0])
        assert apply_review(connection, approval) == "approved"
        assert apply_review(
            connection, decision(rejected_id, action="reject")
        ) == "rejected"

        for invalid, message in [
            (approval, "already decided"),
            (decision(mismatch_id, ids[0]), "differs"),
        ]:
            try:
                apply_review(connection, invalid)
            except ValueError as error:
                assert message in str(error)
            else:
                raise AssertionError("Invalid review was accepted.")

        try:
            apply_review(connection, decision(duplicate_id, ids[0]))
        except UniqueViolation:
            pass
        else:
            raise AssertionError("Duplicate ticket approval was accepted.")

        # Admin inspection is only for this isolated verification.
        connection.execute("RESET ROLE")
        states = dict(connection.execute(
            """
            SELECT id, review_status FROM bridge.review_queue
            WHERE id = ANY(%s)
            """,
            ([approved_id, rejected_id, mismatch_id, duplicate_id],),
        ).fetchall())
        assert states == {
            approved_id: "approved",
            rejected_id: "rejected",
            mismatch_id: "pending",
            duplicate_id: "pending",
        }

        stored = connection.execute(
            "SELECT ticket_id FROM bridge.tickets WHERE ticket_id = ANY(%s)",
            (ids,),
        ).fetchall()
        assert stored == [(ids[0],)]

        print("PASS — approval inserts its corrected ticket.")
        print("PASS — rejection does not insert a ticket.")
        print("PASS — repeat decisions and mismatched IDs are rejected.")
        print("PASS — duplicate approval leaves its review pending.")
    finally:
        connection.rollback()
        connection.close()
        print("Temporary fixture changes rolled back.")


if __name__ == "__main__":
    try:
        main()
    except psycopg.Error as error:
        raise SystemExit(
            f"Database check failed: {type(error).__name__}"
        ) from None
