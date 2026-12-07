Draft runbook for Rashmi’s existing SchemaBridge setup on macOS. PostgreSQL runs directly through Homebrew on port 5434; Docker Desktop is not required. The native database is separate from the old Docker volume and does not contain its historical records.

# Daily startup

Open Terminal and run:

```bash
cd ~/Desktop/schemabridge
source .venv/bin/activate
python start_native_database.py
python review_cli.py list
```

The startup script starts the dedicated database if needed and checks connectivity. Expected final startup message: `PASS — native SchemaBridge database responding on port 5434.` The review command lists pending entries; an empty list is valid.

Start the dashboard in the same terminal:

```bash
python -m streamlit run dashboard.py \
  --server.port 8505 --server.address 127.0.0.1
```

Open [SchemaBridge locally](http://127.0.0.1:8505). Leave this terminal running. Use a second terminal, with the same directory and virtual environment, for checks.

# Local configuration

| Item | Value |
| - | - |
| Project folder | `/Users/rashmidragon/Desktop/schemabridge` |
| Python environment | `.venv` with Python 3.12 |
| PostgreSQL package | Homebrew `postgresql@16` |
| Database host and port | `127.0.0.1:5434` |
| Database name | `schemabridge` |
| Native database directory | `data/native-postgres` inside the project |
| Native startup log | `data/native-postgres.log` inside the project |
| Dashboard | `http://127.0.0.1:8505` |
| MCP transport | stdio; no network listener |

The existing `.env` must contain `POSTGRES_PASSWORD`, `READER_DATABASE_URL`, `INGESTOR_DATABASE_URL`, and `REVIEWER_DATABASE_URL`. Gemini extraction additionally needs `GEMINI_API_KEY` and `GEMINI_MODEL`. Keep actual values private. `.env` and `data/` are ignored by Git; preserve them locally. Reviewer names are audit labels, not authenticated human identities.

# Native database setup and repair

These commands assume the project scripts, SQL files, existing application URLs, and credentials are already present. They are not a complete fresh-clone credential bootstrap.

```bash
brew install postgresql@16
cd ~/Desktop/schemabridge
source .venv/bin/activate
python start_native_database.py
python setup_native_database.py
```

`start_native_database.py` initializes a dedicated cluster only when absent, using the local admin password. `setup_native_database.py` applies `sql/001_schema.sql` and `sql/003_review_permissions.sql`, then creates or configures the three restricted application accounts using the saved URLs. It changes schema and account settings; it is setup work, not a required daily startup step.

Do not run the Docker-based `configure_database.py` or `configure_reviewer.py` for this native setup. Do not start Homebrew’s default PostgreSQL service for this runbook: SchemaBridge uses its own project-local cluster. Do not start Docker Compose on port 5434 while native PostgreSQL is using that port.

# Verification commands

Run offline tests:

```bash
python -m pytest tests/ -q
```

The last reported local run before native setup had 43 passing tests. Run the command to obtain the current count.

Check database access and the MCP interface:

```bash
python check_database.py
python check_storage.py
python check_mcp.py
python check_review_transactions.py
```

Run these in order. `check_database.py` checks restricted connections and denied operations and rolls back its fictional queue insert. `check_storage.py` creates fictional validated ticket TKT-9001 if absent and preserves it on repeat runs. `check_mcp.py` starts a temporary stdio server and checks discovery, retrieval of that fixture, and invalid-limit rejection. `check_review_transactions.py` verifies approval, rejection, repeat-decision rejection, ticket-ID matching, and duplicate-ticket rollback; its fixtures are rolled back. PostgreSQL sequence numbers can advance despite rollback. These checks do not call Gemini.

# Using the dashboard

| View | Behavior |
| - | - |
| Extract ticket | Sends confirmed fictional text to Gemini, validates it, and stores a complete ticket or a review entry. Uses API quota. |
| Validated tickets | Reads up to 100 records using the restricted reader account. No model call. |
| Human review | Reads pending entries with the reviewer account. Saving a confirmed decision writes to PostgreSQL. Approval atomically creates a complete corrected ticket and records the decision. |

Approval requires a corrected ticket with the same ticket ID and no unresolved missing fields. Use source evidence or documented clarification; do not invent missing information. Reject duplicate review submissions if the ticket was already approved. A duplicate validated ticket ID is rejected without overwriting the stored record.

The native setup was verified through restricted-account checks, MCP retrieval, and review transaction checks. Dashboard approval of fictional TKT-9004 was observed, followed by its appearance once in the validated-ticket view.

# MCP startup

A compatible MCP client should launch:

```bash
cd ~/Desktop/schemabridge
source .venv/bin/activate
python mcp_server.py
```

This process speaks MCP over stdio; it is not a browser page. For client configuration, use the absolute interpreter `/Users/rashmidragon/Desktop/schemabridge/.venv/bin/python` and server script `/Users/rashmidragon/Desktop/schemabridge/mcp_server.py`. Start native PostgreSQL first. The currently exposed tool is the read-only `list_validated_tickets`.

# Shutdown

Stop the dashboard with Ctrl+C in its terminal. This does not stop PostgreSQL.

To stop only the dedicated SchemaBridge database cleanly:

```bash
"$(brew --prefix postgresql@16)/bin/pg_ctl" \
  -D "$HOME/Desktop/schemabridge/data/native-postgres" \
  -m fast -w stop
```

This disconnects database clients and rolls back active transactions before shutdown. Saved database files are retained. Run `python start_native_database.py` when you next need the project.

# Troubleshooting

| Symptom | Next action |
| - | - |
| Dashboard says reviews cannot load | Run `python start_native_database.py`, then `python review_cli.py list`. If the CLI succeeds, refresh the dashboard. |
| Port 8505 is occupied | Refresh the existing dashboard. If a separate instance is needed, start Streamlit on port 8506 and open that address. |
| Port 5434 is occupied | Run `lsof -nP -iTCP:5434 -sTCP:LISTEN` to identify the listener. Do not kill it or start another database until its identity is known. |
| Native PostgreSQL startup fails | Read the recent startup log with `tail -n 60 data/native-postgres.log` and check `df -h ~`. Keep credentials out of shared output. |
| Login fails after native initialization | Check the destination and account names without printing passwords. With the correct existing `.env`, rerun `python setup_native_database.py`. |
| Duplicate ticket ID | Preserve the existing ticket. Use a new ID only for a genuinely new fictional ticket. A Gemini call may already have happened before the insert was rejected. |
| No pending reviews | This is normal for a fresh database or after all entries are decided. Do not rerun fixtures unless another entry is intended. |

Do not delete `data/native-postgres`, the old Docker volume, or Docker’s disk image to resolve an application error. Do not reset passwords or overwrite `.env` as a first troubleshooting step. The old Docker records remain separate; restoring them would require a deliberate backup and migration.

# Project reference

[SchemaBridge GitHub repository](https://github.com/Rashmioffcialpage/Structured-Extraction-MCP-Server-SchemaBridge)

This runbook covers the verified local prototype. Schema validity does not establish factual accuracy. The MCP interface remains read-only; human review writes occur through the local CLI or dashboard.

