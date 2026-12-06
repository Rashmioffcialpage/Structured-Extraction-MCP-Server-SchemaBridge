from psycopg.types.json import Jsonb

from review_schemas import ReviewDecision
from storage import insert_ticket


def apply_review(connection, decision: ReviewDecision) -> str:
    decision = ReviewDecision.model_validate(decision.model_dump())

    with connection.transaction():
        row = connection.execute(
            """
            SELECT ticket_id, review_status
            FROM bridge.review_queue
            WHERE id = %s
            FOR UPDATE
            """,
            (decision.review_id,),
        ).fetchone()

        if row is None:
            raise ValueError("Review entry not found.")

        ticket_id, status = row
        if status != "pending":
            raise ValueError("Review entry already decided.")

        corrected = decision.corrected_ticket
        if decision.decision == "approve":
            if corrected.ticket_id != ticket_id:
                raise ValueError("Corrected ticket ID differs from queue entry.")
            insert_ticket(connection, corrected)

        new_status = (
            "approved" if decision.decision == "approve" else "rejected"
        )
        connection.execute(
            """
            UPDATE bridge.review_queue
            SET review_status = %s,
                reviewed_by = %s,
                review_reason = %s,
                reviewed_at = now(),
                corrected_ticket = %s
            WHERE id = %s
            """,
            (
                new_status,
                decision.reviewer,
                decision.reason,
                Jsonb(corrected.model_dump()) if corrected else None,
                decision.review_id,
            ),
        )

    return new_status
