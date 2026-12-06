BEGIN;

REVOKE CREATE ON SCHEMA public FROM PUBLIC;

CREATE SCHEMA IF NOT EXISTS bridge;
REVOKE ALL ON SCHEMA bridge FROM PUBLIC;

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'bridge_reader') THEN
        CREATE ROLE bridge_reader NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'bridge_ingestor') THEN
        CREATE ROLE bridge_ingestor NOLOGIN;
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS bridge.tickets (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id text NOT NULL UNIQUE
        CHECK (ticket_id ~ '^TKT-[0-9]{4}$'),
    category text NOT NULL
        CHECK (category IN ('billing', 'technical', 'account', 'other')),
    priority text NOT NULL
        CHECK (priority IN ('low', 'medium', 'high')),
    summary text NOT NULL
        CHECK (char_length(summary) BETWEEN 10 AND 300),
    requested_action text NOT NULL
        CHECK (char_length(requested_action) BETWEEN 3 AND 300),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS bridge.review_queue (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id text NOT NULL
        CHECK (ticket_id ~ '^TKT-[0-9]{4}$'),
    source_text text NOT NULL,
    reason text NOT NULL
        CHECK (reason IN ('missing_fields', 'repair_exhausted')),
    attempts integer NOT NULL CHECK (attempts BETWEEN 1 AND 2),
    candidate jsonb,
    errors jsonb NOT NULL DEFAULT '[]'::jsonb
        CHECK (jsonb_typeof(errors) = 'array'),
    review_status text NOT NULL DEFAULT 'pending'
        CHECK (review_status IN ('pending', 'approved', 'rejected')),
    created_at timestamptz NOT NULL DEFAULT now()
);

GRANT USAGE ON SCHEMA bridge TO bridge_reader, bridge_ingestor;

-- Reader sees validated records, never raw review-queue source text.
GRANT SELECT ON bridge.tickets TO bridge_reader;

-- Ingestor can add records, but cannot read, update, or delete them.
GRANT INSERT (
    ticket_id, category, priority, summary, requested_action
) ON bridge.tickets TO bridge_ingestor;

GRANT INSERT (
    ticket_id, source_text, reason, attempts, candidate, errors
) ON bridge.review_queue TO bridge_ingestor;

GRANT USAGE ON ALL SEQUENCES IN SCHEMA bridge TO bridge_ingestor;

COMMIT;
