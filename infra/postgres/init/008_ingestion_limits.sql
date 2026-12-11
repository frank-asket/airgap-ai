ALTER TABLE documents
    ADD COLUMN IF NOT EXISTS byte_size BIGINT
    CHECK (byte_size IS NULL OR byte_size >= 0);

CREATE TABLE IF NOT EXISTS document_ingestion_rate_limits (
    workspace_id TEXT NOT NULL,
    subject TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    request_count INTEGER NOT NULL CHECK (request_count > 0),
    PRIMARY KEY (workspace_id, subject, window_start)
);

CREATE INDEX IF NOT EXISTS document_ingestion_rate_limits_window_idx
    ON document_ingestion_rate_limits (window_start);

GRANT SELECT, INSERT, UPDATE, DELETE
    ON TABLE document_ingestion_rate_limits TO airgap_app;

ALTER TABLE document_deletion_outbox
    ADD COLUMN IF NOT EXISTS byte_size BIGINT
    CHECK (byte_size IS NULL OR byte_size >= 0);
