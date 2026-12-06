BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT FROM pg_roles WHERE rolname = 'bridge_reviewer'
    ) THEN
        CREATE ROLE bridge_reviewer NOLOGIN;
    END IF;
END
$$;

ALTER TABLE bridge.review_queue
    ADD COLUMN IF NOT EXISTS reviewed_by text,
    ADD COLUMN IF NOT EXISTS review_reason text,
    ADD COLUMN IF NOT EXISTS reviewed_at timestamptz,
    ADD COLUMN IF NOT EXISTS corrected_ticket jsonb;

GRANT USAGE ON SCHEMA bridge TO bridge_reviewer;
GRANT SELECT ON bridge.review_queue TO bridge_reviewer;

GRANT UPDATE (
    review_status, reviewed_by, review_reason,
    reviewed_at, corrected_ticket
) ON bridge.review_queue TO bridge_reviewer;

GRANT INSERT (
    ticket_id, category, priority, summary, requested_action
) ON bridge.tickets TO bridge_reviewer;

GRANT USAGE ON SEQUENCE bridge.tickets_id_seq TO bridge_reviewer;

COMMIT;
