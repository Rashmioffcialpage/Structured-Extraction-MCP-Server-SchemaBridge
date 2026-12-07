from pathlib import Path
from urllib.parse import unquote, urlsplit

import psycopg
from psycopg import sql
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent


def main():
    settings = dotenv_values(ROOT / ".env")
    accounts = [
        ("READER_DATABASE_URL", "bridge_reader_app", "bridge_reader"),
        ("INGESTOR_DATABASE_URL", "bridge_ingestor_app", "bridge_ingestor"),
        ("REVIEWER_DATABASE_URL", "bridge_reviewer_app", "bridge_reviewer"),
    ]

    credentials = []
    for key, username, role in accounts:
        url = settings.get(key)
        if not url:
            raise ValueError(f"{key} is missing.")

        parsed = urlsplit(url)
        if (
            parsed.scheme not in ("postgres", "postgresql")
            or parsed.hostname != "127.0.0.1"
            or parsed.port != 5434
            or parsed.path != "/schemabridge"
            or parsed.username != username
            or not parsed.password
        ):
            raise ValueError(f"{key} has an unexpected destination or account.")

        credentials.append((username, role, unquote(parsed.password)))

    with psycopg.connect(
        host="127.0.0.1",
        port=5434,
        dbname="schemabridge",
        user="schemabridge_admin",
        password=settings["POSTGRES_PASSWORD"],
        connect_timeout=5,
        autocommit=True,
    ) as connection:
        for filename in [
            "sql/001_schema.sql",
            "sql/003_review_permissions.sql",
        ]:
            connection.execute(
                (ROOT / filename).read_text(encoding="utf-8")
            )
            print("PASS — applied", filename)

        with connection.transaction():
            for username, role, password in credentials:
                exists = connection.execute(
                    "SELECT 1 FROM pg_roles WHERE rolname = %s",
                    (username,),
                ).fetchone()

                if not exists:
                    connection.execute(
                        sql.SQL("CREATE ROLE {} LOGIN").format(
                            sql.Identifier(username)
                        )
                    )

                connection.execute(
                    sql.SQL(
                        "ALTER ROLE {} LOGIN INHERIT NOSUPERUSER "
                        "NOCREATEDB NOCREATEROLE NOREPLICATION "
                        "NOBYPASSRLS PASSWORD {}"
                    ).format(
                        sql.Identifier(username),
                        sql.Literal(password),
                    )
                )
                connection.execute(
                    sql.SQL("GRANT {} TO {}").format(
                        sql.Identifier(role),
                        sql.Identifier(username),
                    )
                )
                connection.execute(
                    sql.SQL("GRANT CONNECT ON DATABASE schemabridge TO {}").format(
                        sql.Identifier(username)
                    )
                )

    print("PASS — reader, ingestor, and reviewer accounts restored.")


if __name__ == "__main__":
    try:
        main()
    except psycopg.Error as error:
        raise SystemExit(
            f"Database setup failed: {type(error).__name__}"
        ) from None
    except ValueError as error:
        raise SystemExit(str(error)) from None
