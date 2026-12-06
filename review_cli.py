import argparse
import json
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from psycopg.rows import dict_row
from pydantic import ValidationError

from review_schemas import ReviewDecision
from review_service import apply_review

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description="Local human-review CLI")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    decide = commands.add_parser("decide")
    decide.add_argument("--file", type=Path, required=True)
    args = parser.parse_args()

    decision = None
    if args.command == "decide":
        decision = ReviewDecision.model_validate_json(
            args.file.read_text(encoding="utf-8")
        )

    url = dotenv_values(ROOT / ".env").get("REVIEWER_DATABASE_URL")
    if not url:
        raise RuntimeError("Reviewer database configuration is missing.")

    with psycopg.connect(url, connect_timeout=5) as connection:
        connection.execute("SET LOCAL statement_timeout = '5s'")
        identity = connection.execute("SELECT current_user").fetchone()[0]
        if identity != "bridge_reviewer_app":
            raise RuntimeError("Expected the restricted reviewer account.")

        if args.command == "list":
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute("""
                    SELECT id, ticket_id, source_text, reason,
                           candidate, created_at
                    FROM bridge.review_queue
                    WHERE review_status = 'pending'
                    ORDER BY id
                    LIMIT 20
                """)
                print(json.dumps(
                    cursor.fetchall(), indent=2, default=str,
                ))
        else:
            status = apply_review(connection, decision)
    # Connection context has committed before reporting success.
    if decision is not None:
        print(f"PASS — review {decision.review_id} committed as {status}.")


if __name__ == "__main__":
    try:
        main()
    except ValidationError:
        raise SystemExit("Invalid review decision JSON; no decision saved.") from None
    except psycopg.Error as error:
        raise SystemExit(
            f"Database operation failed: {type(error).__name__}."
        ) from None
    except (ValueError, RuntimeError) as error:
        raise SystemExit(str(error)) from None
    except OSError:
        raise SystemExit("Could not read the decision file.") from None
