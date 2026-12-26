-- Durable events: received webhooks and events the app emits itself.
-- app/services/events.py is the only code that should write to this table.
CREATE TABLE events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    type text NOT NULL,
    source text NOT NULL,
    dedupe_key text,
    payload jsonb NOT NULL,
    status text NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'processing', 'done', 'failed')),
    attempts integer NOT NULL DEFAULT 0,
    -- pending: do not run before this time. processing: the lease ends here.
    available_at timestamptz NOT NULL DEFAULT now(),
    last_error text,
    created_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    -- NULL keys never conflict, so events without a key are always stored.
    UNIQUE (source, dedupe_key)
);
CREATE INDEX events_due ON events (available_at) WHERE status IN ('pending', 'processing');
CREATE INDEX events_finished ON events (finished_at) WHERE status = 'done';
