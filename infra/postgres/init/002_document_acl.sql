ALTER TABLE documents
    ADD COLUMN IF NOT EXISTS owner_subject TEXT;

UPDATE documents
SET owner_subject = 'legacy-migration'
WHERE owner_subject IS NULL;

ALTER TABLE documents
    ALTER COLUMN owner_subject SET NOT NULL;

CREATE TABLE IF NOT EXISTS document_acl (
    document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    subject TEXT NOT NULL,
    permission TEXT NOT NULL CHECK (permission IN ('read', 'write')),
    granted_by TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (document_id, subject)
);

CREATE INDEX IF NOT EXISTS document_acl_subject_permission_idx
    ON document_acl (subject, permission, document_id);
