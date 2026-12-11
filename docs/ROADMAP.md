# Roadmap

Status is updated as implementation and verification evidence becomes available. A checked box means implemented and verified, not merely planned.

## M0 — Repository and engineering foundation
- [x] Establish product scope and repository conventions.
- [x] Add initial architecture and security documentation.
- [x] Add minimal FastAPI application and health test.
- [x] Add Docker development entry point.
- [x] Add pinned direct dependencies, linting, formatting, type checking, and CI workflow.
- [ ] Generate and commit a fully resolved transitive dependency lock with hashes.
- [ ] Review scaffold on a clean machine and verify Docker build.

## M1 — Local inference runtime
- [x] Add inference provider interface and Ollama adapter.
- [x] Add runtime readiness check and non-streaming chat endpoint.
- [x] Add local embedding endpoint.
- [x] Integrate Ollama through an opt-in Compose profile.
- [x] Document explicit model setup and model-license review.
- [x] Add mocked provider and API tests.
- [ ] Select model identifiers after host hardware and storage review.
- [ ] Run real inference smoke tests.
- [ ] Verify inference with external network disabled.
- [ ] Record hardware, memory, latency, and throughput baselines.

## M2 — Private document intelligence

Implementation is in progress on `feat/m2-private-document-intelligence`. The first slice adds a pgvector schema, bounded text-PDF ingestion, local embeddings, workspace-filtered retrieval, deletion, and transactional re-indexing with embedding-model provenance. Checklist items remain unchecked until CI and database-backed integration tests pass.
- [ ] Add PostgreSQL and pgvector.
- [ ] Add upload validation and safe document storage.
- [ ] Implement extraction, chunking, local embeddings, and indexing.
- [ ] Implement permission-filtered retrieval and source citations.
- [ ] Add document deletion and re-indexing workflows.
- [ ] Evaluate retrieval quality using synthetic datasets.

## M3 — Enterprise security

Implementation is in progress on `feat/m3-oidc-rbac-document-acl`. The branch adds RS256 OIDC validation, local Keycloak realm configuration, signed workspace and role claims, owner/ACL-filtered document access, mutation-level authorization, and append-only audit events. Checklist items remain unchecked until CI and security review pass.
- [ ] Integrate and verify local OIDC identity provider.
- [ ] Verify server-side RBAC and document-level authorization.
- [ ] Verify append-oriented audit events and access controls.
- [ ] Add malware scanning and parser isolation.
- [ ] Complete threat model and security test suite.

## M4 — Industry demonstrations
- [ ] Build synthetic financial-services policy and compliance corpus.
- [ ] Build synthetic healthcare administrative corpus.
- [ ] Demonstrate role-restricted answers and source citations.
- [ ] Explicitly exclude autonomous clinical and credit decisions.

## M5 — Evaluation and reliability
- [ ] Build repeatable answer and retrieval evaluation harness.
- [ ] Measure citation correctness, groundedness, latency, and resource use.
- [ ] Test malformed inputs, model failures, and recovery.
- [ ] Publish reproducible benchmark methodology and results.

## M6 — Offline deployment
- [ ] Produce versioned image and model bundles.
- [ ] Generate checksums and signed manifests.
- [ ] Test clean installation without internet access.
- [ ] Verify runtime egress restrictions and DNS behavior.
- [ ] Test backup, restore, and controlled offline updates.
- [ ] Publish deployment verification evidence.

## M7 — FDE case study
- [ ] Document customer discovery assumptions and workflow mapping.
- [ ] Publish architecture, trade-offs, and security model.
- [ ] Publish measured benchmark and deployment results.
- [ ] Prepare finance and healthcare demonstrations.
