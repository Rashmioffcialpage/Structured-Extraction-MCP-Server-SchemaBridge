from pathlib import Path
import secrets
import subprocess

from dotenv import dotenv_values, set_key

ROOT = Path(__file__).resolve().parent


def main():
    path = ROOT / ".env"
    if dotenv_values(path).get("REVIEWER_DATABASE_URL"):
        print("Reviewer credentials already configured; preserved unchanged.")
        return

    password = secrets.token_hex(24)
    sql = f"""
BEGIN;
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT FROM pg_roles WHERE rolname = 'bridge_reviewer_app'
    ) THEN
        CREATE ROLE bridge_reviewer_app LOGIN;
    END IF;
END
$$;

ALTER ROLE bridge_reviewer_app
    NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS
    PASSWORD '{password}';

GRANT bridge_reviewer TO bridge_reviewer_app;
GRANT CONNECT ON DATABASE schemabridge TO bridge_reviewer_app;
COMMIT;
"""
    result = subprocess.run(
        [
            "docker", "compose", "exec", "-T", "db",
            "psql", "-v", "ON_ERROR_STOP=1",
            "-U", "schemabridge_admin", "-d", "schemabridge",
        ],
        input=sql,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    if result.returncode:
        raise SystemExit("Reviewer setup failed; check database health.")

    path.chmod(0o600)
    set_key(
        str(path),
        "REVIEWER_DATABASE_URL",
        f"postgresql://bridge_reviewer_app:{password}"
        "@127.0.0.1:5434/schemabridge",
    )

    template = ROOT / ".env.example"
    text = template.read_text(encoding="utf-8")
    if "REVIEWER_DATABASE_URL=" not in text.splitlines():
        template.write_text(
            text.rstrip() + "\nREVIEWER_DATABASE_URL=\n",
            encoding="utf-8",
        )
    print("PASS — reviewer credentials saved locally without displaying them.")


if __name__ == "__main__":
    main()
