DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'airgap_app') THEN
        EXECUTE 'CREATE ROLE airgap_app LOGIN';
    END IF;
END;
$$;

GRANT CONNECT ON DATABASE airgap TO airgap_app;
GRANT USAGE ON SCHEMA public TO airgap_app;
GRANT SELECT, INSERT, UPDATE, DELETE
    ON TABLE documents, document_chunks, document_acl
    TO airgap_app;

REVOKE ALL PRIVILEGES ON TABLE audit_events FROM PUBLIC;
REVOKE ALL PRIVILEGES ON TABLE audit_events FROM airgap_app;
GRANT INSERT ON TABLE audit_events TO airgap_app;
GRANT USAGE ON SEQUENCE audit_events_id_seq TO airgap_app;
REVOKE UPDATE, DELETE, TRUNCATE ON TABLE audit_events FROM airgap_app;

ALTER DEFAULT PRIVILEGES FOR ROLE airgap IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO airgap_app;
ALTER DEFAULT PRIVILEGES FOR ROLE airgap IN SCHEMA public
    GRANT USAGE ON SEQUENCES TO airgap_app;
