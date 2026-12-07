from pathlib import Path
import socket
import subprocess
import tempfile

import psycopg
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "native-postgres"
LOG = ROOT / "data" / "native-postgres.log"


def main():
    settings = dotenv_values(ROOT / ".env")
    password = settings.get("POSTGRES_PASSWORD")
    if not password:
        raise SystemExit("POSTGRES_PASSWORD is missing from .env.")

    prefix = subprocess.check_output(
        ["brew", "--prefix", "postgresql@16"], text=True,
    ).strip()
    binaries = Path(prefix) / "bin"

    running = False
    if (DATA / "PG_VERSION").exists():
        status = subprocess.run(
            [str(binaries / "pg_ctl"), "-D", str(DATA), "status"],
            capture_output=True, timeout=10,
        )
        running = status.returncode == 0

    if not running:
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", 5434)) == 0:
                raise SystemExit(
                    "Port 5434 is occupied. No database changes made."
                )

        DATA.parent.mkdir(parents=True, exist_ok=True)

        if not (DATA / "PG_VERSION").exists():
            if DATA.exists() and any(DATA.iterdir()):
                raise SystemExit(
                    "Database directory is nonempty; preserved for inspection."
                )

            with tempfile.TemporaryDirectory() as temporary:
                password_file = Path(temporary) / "password"
                password_file.touch(mode=0o600)
                password_file.write_text(password + "\n", encoding="utf-8")
                subprocess.run(
                    [
                        str(binaries / "initdb"),
                        "-D", str(DATA),
                        "-U", "schemabridge_admin",
                        "--auth-host=scram-sha-256",
                        "--auth-local=scram-sha-256",
                        "--encoding=UTF8",
                        "--locale=C",
                        f"--pwfile={password_file}",
                    ],
                    check=True,
                )

            with (DATA / "postgresql.conf").open(
                "a", encoding="utf-8",
            ) as handle:
                handle.write(
                    "\n# Dedicated local SchemaBridge instance\n"
                    "listen_addresses = '127.0.0.1'\n"
                    "port = 5434\n"
                    "unix_socket_directories = ''\n"
                )

        subprocess.run(
            [
                str(binaries / "pg_ctl"),
                "-D", str(DATA),
                "-l", str(LOG),
                "-w", "-t", "30", "start",
            ],
            check=True,
        )

    with psycopg.connect(
        host="127.0.0.1",
        port=5434,
        dbname="postgres",
        user="schemabridge_admin",
        password=password,
        connect_timeout=5,
        autocommit=True,
    ) as connection:
        exists = connection.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s",
            ("schemabridge",),
        ).fetchone()
        if not exists:
            connection.execute("CREATE DATABASE schemabridge")

    print("PASS — native SchemaBridge database responding on port 5434.")


if __name__ == "__main__":
    try:
        main()
    except psycopg.Error as error:
        raise SystemExit(
            f"Database connection failed: {type(error).__name__}"
        ) from None
