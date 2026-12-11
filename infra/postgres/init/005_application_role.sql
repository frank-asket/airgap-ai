DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'airgap_app') THEN
        EXECUTE 'CREATE ROLE airgap_app LOGIN';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'airgap_audit_reader') THEN
        EXECUTE 'CREATE ROLE airgap_audit_reader LOGIN';
    END IF;
END;
$$;

GRANT USAGE ON SCHEMA public TO airgap_app;
GRANT SELECT, INSERT, DELETE
    ON TABLE documents, document_chunks, document_acl
    TO airgap_app;
REVOKE UPDATE ON TABLE documents, document_chunks, document_acl FROM airgap_app;
GRANT UPDATE (embedding_model) ON TABLE documents TO airgap_app;
GRANT UPDATE (permission, granted_by) ON TABLE document_acl TO airgap_app;

REVOKE ALL PRIVILEGES ON TABLE audit_events FROM PUBLIC;
REVOKE ALL PRIVILEGES ON TABLE audit_events FROM airgap_app;
GRANT INSERT ON TABLE audit_events TO airgap_app;
GRANT USAGE ON SEQUENCE audit_events_id_seq TO airgap_app;
REVOKE UPDATE, DELETE, TRUNCATE ON TABLE audit_events FROM airgap_app;

REVOKE ALL PRIVILEGES ON TABLE documents, document_chunks, document_acl
    FROM airgap_audit_reader;
REVOKE ALL PRIVILEGES ON TABLE audit_events FROM airgap_audit_reader;
GRANT USAGE ON SCHEMA public TO airgap_audit_reader;
GRANT SELECT ON TABLE audit_events TO airgap_audit_reader;
