# M2 document intelligence

## First implementation boundary

The initial ingestion slice accepts text-based PDF files only. Files are parsed in memory with PyMuPDF, normalized, split into overlapping chunks, embedded through the configured local inference provider, and stored in PostgreSQL with pgvector. Retrieval uses exact cosine-distance ordering and returns document IDs, page-independent chunk references, and snippets.

Scanned PDFs require OCR and are intentionally rejected when no extractable text is present. Office files, archives, images, OCR, malware scanning, and asynchronous ingestion are not part of this first slice.

## Persistence

- PostgreSQL runs with the pgvector extension.
- The documents table stores workspace-scoped metadata and a random storage key.
- The document_chunks table stores extracted text and its embedding.
- The API stores original files under a mounted data directory using generated UUID names, never the client filename.
- Database initialization SQL is mounted into the official PostgreSQL initialization directory. It runs only when the database volume is first initialized; existing volumes require an explicit migration procedure.

## Security boundary in this milestone

Document endpoints are disabled unless DOCUMENT_API_KEY is configured. The key is a single trusted-operator credential for a local development/demo deployment. X-Workspace-ID scopes each operation and every retrieval query, but it is not user authentication and must not be treated as tenant authorization. Do not expose this API to untrusted networks or use it for multi-user production data.

M3 must replace this bootstrap gate with local OIDC, derive workspace and subject identity from verified claims, enforce document-level ACLs before retrieval and citation output, and add append-oriented audit events.

Uploaded PDFs are untrusted. Parsing is bounded by file size and page count, but this is not a substitute for malware scanning or sandboxed parsing. Keep deployments on trusted networks until those controls exist.

## Retrieval behavior

Embeddings are generated locally through the inference adapter. The embedding model must remain consistent for a corpus; changing it requires a full re-index. The initial schema deliberately leaves vector dimensions unconstrained because no embedding model has been selected or benchmarked. Exact search is used until a model and vector dimension are fixed and an appropriate ANN index is selected.
