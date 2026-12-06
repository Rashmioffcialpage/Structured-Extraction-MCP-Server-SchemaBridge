BEGIN;

SET LOCAL ROLE bridge_ingestor;

INSERT INTO bridge.tickets (
    ticket_id, category, priority, summary, requested_action
) VALUES (
    'TKT-9999', 'billing', 'low',
    'Fictional permission-boundary test ticket.',
    'Review the fictional duplicate charge.'
);

RESET ROLE;
SET LOCAL ROLE bridge_reader;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM bridge.tickets WHERE ticket_id = 'TKT-9999'
    ) THEN
        RAISE EXCEPTION 'Reader could not read the inserted ticket.';
    END IF;

    BEGIN
        DELETE FROM bridge.tickets WHERE ticket_id = 'TKT-9999';
        RAISE EXCEPTION 'FAIL: reader could delete tickets.';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'PASS — reader cannot delete tickets.';
    END;

    BEGIN
        PERFORM 1 FROM bridge.review_queue;
        RAISE EXCEPTION 'FAIL: reader could read raw review data.';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'PASS — reader cannot read raw review data.';
    END;
END
$$;

RESET ROLE;
SET LOCAL ROLE bridge_ingestor;

DO $$
BEGIN
    BEGIN
        PERFORM 1 FROM bridge.tickets;
        RAISE EXCEPTION 'FAIL: ingestor could read tickets.';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'PASS — ingestor cannot read tickets.';
    END;

    BEGIN
        UPDATE bridge.tickets SET priority = 'high';
        RAISE EXCEPTION 'FAIL: ingestor could update tickets.';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'PASS — ingestor cannot update tickets.';
    END;
END
$$;

RESET ROLE;

-- Remove the fictional test record.
ROLLBACK;
