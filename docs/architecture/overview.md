# Architecture overview

## Goals

NYA Intelligence is designed for local-first enterprise deployments where data processing and inference remain under the customer's operational control. The first product capability is permission-aware document intelligence for financial-services and healthcare administrative workflows.

## Logical components

1. **Web application:** user-facing chat, document management, and administration.
2. **API:** authentication integration, authorization, document lifecycle, retrieval orchestration, audit events, and health/readiness endpoints.
3. **Document pipeline:** file validation, malware-scanning integration point, text extraction, chunking, metadata, and indexing.
4. **Retrieval layer:** permission-filtered lexical/vector retrieval with source provenance.
5. **Inference adapter:** provider interface with a local runtime implementation; external providers are excluded from the offline deployment profile.
6. **Persistence:** relational metadata, audit records, and vector representations.
7. **Operations:** structured logs, metrics, backups, model inventory, and signed update artifacts.

## Trust boundaries

- Browser to API: authenticated transport; never trust client-supplied roles or document permissions.
- API to files/database: least-privilege service identities and validated paths/queries.
- Retrieval to model: retrieved content is untrusted data, not instructions.
- Deployment to host: containers are not a security boundary by themselves; host hardening and network policy are required.
- Update supply chain: images and model artifacts must be pinned, checksummed, provenance-tracked, and signature-verified.

## Offline deployment requirements

A deployment may be called air-gapped only after documented verification that it has no route to external networks and all runtime dependencies are locally available. Verification must include DNS and egress tests, packet or firewall evidence, clean installation from an offline bundle, and operation after physical or logical disconnection.

## Initial deployment topology

The development topology contains a FastAPI service, PostgreSQL with pgvector, an opt-in Ollama runtime, and an opt-in Keycloak OIDC identity provider. The API stores uploaded PDFs in a dedicated persistent volume. The first document slice uses synchronous extraction and exact vector search. Production topology, redundancy, encryption-at-rest, hardened identity, backup, and disaster recovery remain deployment-specific design work.
