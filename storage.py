from psycopg.rows import dict_row

from schemas import TicketExtraction


def insert_ticket(connection, ticket: TicketExtraction) -> None:
    # Revalidate even when the caller passes a model instance.
    validated = TicketExtraction.model_validate(ticket.model_dump())
    if validated.missing_fields:
        raise ValueError("Incomplete tickets require human review.")

    connection.execute(
        """
        INSERT INTO bridge.tickets
            (ticket_id, category, priority, summary, requested_action)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (
            validated.ticket_id,
            validated.category,
            validated.priority,
            validated.summary,
            validated.requested_action,
        ),
    )


def list_tickets(connection, limit: int = 20) -> list[dict]:
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer between 1 and 100.")

    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT ticket_id, category, priority, summary,
                   requested_action, created_at
            FROM bridge.tickets
            ORDER BY created_at DESC, id DESC
            LIMIT %s
            """,
            (limit,),
        )
        return cursor.fetchall()


def insert_review(connection, record: dict) -> None:
    from psycopg.types.json import Jsonb

    connection.execute(
        """
        INSERT INTO bridge.review_queue
            (ticket_id, source_text, reason, attempts, candidate, errors)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (
            record["ticket_id"],
            record["source_text"],
            record["reason"],
            record["attempts"],
            Jsonb(record["candidate"]),
            Jsonb(record["errors"]),
        ),
    )


def insert_review(connection, record: dict) -> None:
    from psycopg.types.json import Jsonb

    connection.execute(
        """
        INSERT INTO bridge.review_queue
            (ticket_id, source_text, reason, attempts, candidate, errors)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (
            record["ticket_id"],
            record["source_text"],
            record["reason"],
            record["attempts"],
            Jsonb(record["candidate"]),
            Jsonb(record["errors"]),
        ),
    )
