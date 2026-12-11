CREATE TABLE IF NOT EXISTS document_deletion_outbox (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL,
    workspace_id TEXT NOT NULL,
    actor_subject TEXT NOT NULL,
    storage_key TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    available_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    locked_until TIMESTAMPTZ,
    last_error TEXT,
    completed_at TIMESTAMPTZ,
    failed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (completed_at IS NULL OR failed_at IS NULL)
);

CREATE INDEX IF NOT EXISTS document_deletion_outbox_ready_idx
    ON document_deletion_outbox (available_at, created_at)
    WHERE completed_at IS NULL AND failed_at IS NULL;

GRANT SELECT, INSERT ON TABLE document_deletion_outbox TO airgap_app;
GRANT UPDATE (
    attempts, available_at, locked_until, last_error, completed_at, failed_at
) ON TABLE document_deletion_outbox TO airgap_app;
