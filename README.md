# SchemaBridge — Structured Extraction & MCP Server

A local support-ticket extraction prototype using Gemini, Pydantic,
PostgreSQL, and the Model Context Protocol (MCP).

## Workflow

Unstructured ticket → schema-constrained extraction → local validation →
bounded repair → validated database record or pending human review.

## Features

- Strict schemas with forbidden extra fields and missing-field policies.
- Up to two model calls per extraction: initial response plus one repair.
- PostgreSQL validated-ticket storage and a dead-letter review queue.
- Parameterized SQL and separate reader/ingestor database accounts.
- Read-only MCP stdio tool with a 1–100 record limit.
- Input validation before model requests.

## Verified results

- 33 offline tests passed locally.
- Four live fictional extraction-label/routing cases passed.
- Restricted database connection and permission-denial checks passed.
- Live extraction → PostgreSQL → MCP retrieval verified.
- Incomplete extraction routed to review and excluded from validated tickets.

These checks do not establish general extraction accuracy or factual
faithfulness.

## Local setup

Requires Python 3.12, Docker Compose, and a Gemini API key.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Create a local `.env` containing a randomly generated
`POSTGRES_PASSWORD`. Do not commit credentials.

The Compose file uses `pull_policy: never`; download the image if needed:

```bash
docker pull postgres:16-alpine
docker compose up -d --wait db

docker compose exec -T db \
  psql -v ON_ERROR_STOP=1 \
  -U schemabridge_admin -d schemabridge < sql/001_schema.sql

python configure_database.py
python configure_gemini.py
```

## Checks and execution

```bash
python -m pytest tests/ -q
python check_database.py
python check_storage.py
python check_mcp.py
```

The storage check creates fictional ticket TKT-9001 for the MCP check.

Run the MCP server through a compatible stdio client:

```bash
python mcp_server.py
```

Live extraction and evaluation consume Gemini quota:

```bash
python ingest_ticket.py \
  --ticket-id TKT-0100 \
  --text "I was charged twice. Please refund the duplicate charge. No rush."

python evaluate_extraction.py
```

Use an unused ticket ID. Duplicate validated IDs are rejected without
overwriting the stored ticket. Review submissions can create multiple entries.

## Access boundaries

- Reader: SELECT on validated tickets; no review-queue access.
- Ingestor: permitted INSERT operations; no SELECT, UPDATE, or DELETE.
- MCP: read-only ticket listing using the reader account.
- Admin: local setup and inspection.

## Limitations and next steps

Use fictional data during development. Schema validity does not prove
factual accuracy, and missing-field routing is not calibrated confidence.

Human review decisions, write-capable MCP tools, invoice extraction,
a dashboard, and recovery of unsaved results after database failures
are not implemented yet.
## Run without Docker

See the [Docker-free startup guide](docs/docker-free-startup.md)
for PostgreSQL setup, dashboard startup, and verification commands## Dashboard

### Ticket extraction
![Ticket extraction](screenshots/extraction.png)

### Validated tickets
![Validated tickets](screenshots/validated-tickets.png)

### Human review
![Human review](screenshots/human-review.png).