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

The append-only `audit_events` table records actor, workspace, action, resource reference, and limited metadata. Upload, re-index, ACL grant/revoke, and deletion events are inserted inside the same PostgreSQL transaction as their corresponding mutations. Triggers reject UPDATE, DELETE, and TRUNCATE. The API connects as `airgap_app`. It has document read/insert/delete grants and column-scoped UPDATE rights only for the embedding model and ACL permission/grant metadata. It can insert audit events but cannot read or mutate them. The separate `airgap_audit_reader` role can read audit events only and has no document-table access. The privileged database-owner credential is not passed to the API. Search events are recorded after the read query because the search itself does not mutate state. Protected independent audit export is still outstanding. The database owner or superuser can still disable triggers.

Uploaded PDFs are untrusted. Parsing is bounded by file size and page count, but this is not a substitute for malware scanning or sandboxed parsing. Keep deployments on trusted networks until those controls exist.

## Retrieval behavior

Embeddings are generated locally through the inference adapter. The embedding model identifier is stored per document, and retrieval filters out vectors produced by other models. The re-index endpoint replaces a document's chunks and model identifier in one transaction; a failed transaction preserves the previous index. The initial schema deliberately leaves vector dimensions unconstrained because no embedding model has been selected or benchmarked. Exact search is used until a model and vector dimension are fixed and an appropriate ANN index is selected.


## Document deletion lifecycle

Deleting a document is a database-first, asynchronous workflow. The API transaction deletes the workspace-authorized document row (cascading its chunks), inserts a `document_deletion_outbox` job containing the generated storage key and audit context, and appends the deletion audit event. These three database changes commit or roll back together. The API no longer attempts filesystem deletion in the request path.

The dedicated `document-cleanup-worker` shares the document volume with the API. It claims due jobs using `FOR UPDATE SKIP LOCKED` and a time-limited lease, then unlinks the file outside the database transaction. Successful deletion is marked complete. Missing files count as success, so a worker crash after unlinking but before acknowledging the job is safe to retry. Transient filesystem or database failures release the lease and schedule capped exponential backoff. Malformed storage keys are marked failed for operator review. The worker accepts only canonical UUID `.pdf` keys and unlinks the directory entry without following symlinks.

Multiple worker replicas can safely share the queue. Jobs with expired leases become eligible again after a worker crash. Completed and permanently failed jobs remain in the outbox for operational inspection; retention and archival are future operational tasks.
