from pathlib import Path
import os
import secrets
import subprocess

ROOT = Path(__file__).resolve().parent


def main():
    path = ROOT / ".env"
    existing = path.read_text(encoding="utf-8") if path.exists() else ""

    keys = ("READER_DATABASE_URL", "INGESTOR_DATABASE_URL")
    if any(
        line.startswith(key + "=")
        for line in existing.splitlines()
        for key in keys
    ):
        raise SystemExit(
            "Application credentials already present; no changes made."
        )

    reader_password = secrets.token_hex(24)
    ingestor_password = secrets.token_hex(24)

    # Passwords contain only generated hexadecimal characters.
    sql = f"""
BEGIN;
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT FROM pg_roles WHERE rolname = 'bridge_reader_app'
    ) THEN
        CREATE ROLE bridge_reader_app LOGIN;
    END IF;
    IF NOT EXISTS (
        SELECT FROM pg_roles WHERE rolname = 'bridge_ingestor_app'
    ) THEN
        CREATE ROLE bridge_ingestor_app LOGIN;
    END IF;
END
$$;

ALTER ROLE bridge_reader_app
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS
    PASSWORD '{reader_password}';
ALTER ROLE bridge_ingestor_app
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS
    PASSWORD '{ingestor_password}';

GRANT bridge_reader TO bridge_reader_app;
GRANT bridge_ingestor TO bridge_ingestor_app;
GRANT CONNECT ON DATABASE schemabridge
    TO bridge_reader_app, bridge_ingestor_app;
COMMIT;
"""

    result = subprocess.run(
        [
            "docker", "compose", "exec", "-T", "db",
            "psql", "-v", "ON_ERROR_STOP=1",
            "-U", "schemabridge_admin", "-d", "schemabridge",
        ],
        input=sql,
        text=True,
        capture_output=True,
        cwd=ROOT,
    )
    if result.returncode:
        raise SystemExit(
            "Database credential setup failed. "
            "Check that the database container is healthy."
        )

    additions = (
        "\nREADER_DATABASE_URL="
        f"postgresql://bridge_reader_app:{reader_password}"
        "@127.0.0.1:5434/schemabridge\n"
        "INGESTOR_DATABASE_URL="
        f"postgresql://bridge_ingestor_app:{ingestor_password}"
        "@127.0.0.1:5434/schemabridge\n"
    )

    temporary = ROOT / ".env.tmp"
    descriptor = os.open(
        temporary,
        os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
        0o600,
    )
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(existing.rstrip() + "\n" + additions)
    temporary.chmod(0o600)
    temporary.replace(path)
    print("PASS — separate application credentials saved locally.")


if __name__ == "__main__":
    main()
