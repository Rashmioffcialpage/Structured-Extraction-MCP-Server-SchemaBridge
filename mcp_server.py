import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

from storage import list_tickets

ROOT = Path(__file__).resolve().parent
mcp = FastMCP("SchemaBridge")


@mcp.tool()
def list_validated_tickets(limit: int = 20) -> list[dict]:
    """List validated tickets. Limit: 1–100. No raw review data or writes."""
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer between 1 and 100.")

    # Load only the reader URL into this process.
    from dotenv import dotenv_values

    url = os.environ.get("READER_DATABASE_URL")
    if not url:
        url = dotenv_values(ROOT / ".env").get("READER_DATABASE_URL")
    if not url:
        raise RuntimeError("Reader database configuration is missing.")

    try:
        with psycopg.connect(url, connect_timeout=5) as connection:
            connection.execute("SET TRANSACTION READ ONLY")
            connection.execute("SET LOCAL statement_timeout = '5s'")

            identity = connection.execute(
                "SELECT current_user"
            ).fetchone()[0]
            if identity != "bridge_reader_app":
                raise RuntimeError("Expected the restricted reader account.")

            rows = list_tickets(connection, limit=limit)
            return [
                {
                    **row,
                    "created_at": row["created_at"].isoformat(),
                }
                for row in rows
            ]
    except psycopg.Error:
        raise RuntimeError("Ticket database request failed.") from None


if __name__ == "__main__":
    mcp.run(transport="stdio")
