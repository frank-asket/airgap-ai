# M2 document intelligence

## First implementation boundary

The initial ingestion slice accepts text-based PDF files only. Files are parsed in memory with PyMuPDF, normalized, split into overlapping chunks, embedded through the configured local inference provider, and stored in PostgreSQL with pgvector. Retrieval uses exact cosine-distance ordering and returns document IDs, page-independent chunk references, and snippets.

Scanned PDFs require OCR and are intentionally rejected when no extractable text is present. Office files, archives, images, OCR, malware scanning, and asynchronous ingestion are not part of this first slice.

## Persistence

- PostgreSQL runs with the pgvector extension.
- The documents table stores workspace-scoped metadata, a random storage key, and the exact embedding model identifier used for its current index.
- The document_chunks table stores extracted text and its embedding.
- The API stores original files under a mounted data directory using generated UUID names, never the client filename.
- Database initialization SQL is mounted into the official PostgreSQL initialization directory. It runs only when the database volume is first initialized; existing volumes require an explicit migration procedure.

## Authentication and authorization boundary

Protected routes require RS256 OIDC access tokens. The API validates the signing key from the configured JWKS endpoint, issuer, audience, expiry, subject, workspace ID, and roles. Workspace identity is derived only from the verified token. The bundled Keycloak profile is a local development identity provider, not a production-hardened configuration.

Documents record an owner subject. The `document_acl` table grants a subject `read` or `write` access. Retrieval filters by workspace and owner/ACL in the SQL query before returning any snippet. Re-index and delete operations repeat authorization in their database mutations. The `document_admin` role bypasses document ACLs only within the workspace in the verified token. `document_reader` and `document_writer` roles gate search and mutation capabilities.

The append-only `audit_events` table records actor, workspace, action, resource reference, and limited metadata. Upload, re-index, ACL grant/revoke, and deletion events are inserted inside the same PostgreSQL transaction as their corresponding mutations. Triggers reject UPDATE, DELETE, and TRUNCATE. The API connects as `airgap_app`. It has document read/insert/delete grants and column-scoped UPDATE rights only for the embedding model and ACL permission/grant metadata. It can insert audit events but cannot read or mutate them. The separate `airgap_audit_reader` role can read audit events only and has no document-table access. The privileged database-owner credential is not passed to the API. Search events are recorded after the read query because the search itself does not mutate state. A dedicated read-only audit-reader role and protected export are still outstanding. The database owner or superuser can still disable triggers.

Uploaded PDFs are untrusted. Parsing is bounded by file size and page count, but this is not a substitute for malware scanning or sandboxed parsing. Keep deployments on trusted networks until those controls exist.

## Retrieval behavior

Embeddings are generated locally through the inference adapter. The embedding model identifier is stored per document, and retrieval filters out vectors produced by other models. The re-index endpoint replaces a document's chunks and model identifier in one transaction; a failed transaction preserves the previous index. The initial schema deliberately leaves vector dimensions unconstrained because no embedding model has been selected or benchmarked. Exact search is used until a model and vector dimension are fixed and an appropriate ANN index is selected.
