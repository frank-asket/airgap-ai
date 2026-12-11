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

M3 implementation is in `feat/m3-oidc-rbac-document-acl`; M3.1 hardening is in `feat/m3-security-hardening`. The hardening slice moves document mutation audit writes into the same PostgreSQL transaction as each mutation, protects audit rows from UPDATE/DELETE/TRUNCATE, separates the API and audit-reader database roles, and requires writer/admin roles for ACL administration. CI and database integration tests pass. The database-owner threat and filesystem cleanup recovery remain open.
- [ ] Integrate and verify local OIDC identity provider.
- [ ] Verify server-side RBAC and document-level authorization.
- [x] Write upload, re-index, ACL grant/revoke, and deletion audit events atomically with their database mutations.
- [x] Reject audit UPDATE, DELETE, and TRUNCATE operations at the table trigger layer.
- [x] Require writer/admin roles for ACL administration.
- [x] Add rollback test proving a failed audit insert rolls back document and chunk creation.
- [x] Separate privileged database-owner/migration and least-privilege application roles.
- [x] Add a dedicated read-only audit-reader role with no document access.
- [ ] Export audit events to protected, independently administered storage.
- [x] Add a transactional file-deletion outbox and leased recovery worker with idempotent cleanup and retry backoff.
- [x] Add fail-closed local malware scanning before PDF parsing and indexing.
- [x] Run PDF parsing in a resource-limited child process with a hard timeout.
- [x] Move parsing into a dedicated network-isolated container with CPU, memory, PID and filesystem limits.
- [x] Enforce per-workspace storage quotas and per-user upload rate limits.
- [x] Verify live ClamAV daemon startup and clean/EICAR verdicts in CI.
- [ ] Monitor signature freshness and verify update operations on a deployment host.
- [ ] Complete identity lifecycle, token rotation, and security review.

## M4 — Industry demonstrations
- [x] Build synthetic financial-services policy and compliance corpus.
- [x] Build synthetic healthcare administrative corpus.
- [ ] Run the finance access-control demonstration with distinct writer, reader, ungranted, and cross-workspace users.
- [x] Add local grounded-answer generation with ACL-filtered retrieval, untrusted-source handling, citation validation, and abstention tests.
- [x] Explicitly exclude autonomous clinical and credit decisions.

## M5 — Evaluation and reliability
- [x] Build repeatable answer and retrieval evaluation harness with synthetic finance/healthcare cases, retrieval ranking, citation checks, abstention probe, and latency metrics.
- [x] Add expected-source citation precision, per-case CSV export, and evaluation-client CPU/peak-RSS reporting.
- [ ] Measure citation correctness, groundedness, latency, and API/Ollama container resource use on a documented host.
- [x] Test malformed answer requests, role denial, weak-retrieval abstention, invalid citations, and local model failure.
- [ ] Verify recovery after model/runtime restarts and interrupted ingestion.
- [x] Document reproducible host benchmark methodology, resource sampling, and claim-level citation review.
- [x] Add a runner for warm-up, three measured passes, and concurrent Docker resource sampling.
- [ ] Publish benchmark results after real local-model runs.

## M6 — Offline deployment

Implementation was merged from PR #9 into `feat/m4-industry-demonstrations`. The deterministic SHA-256 inventory tool, Docker image bundle packager, optional staged Ollama model-directory inclusion, and detached Cosign signing/verification helper are present. Disconnected host installation, a real signed release, egress evidence, and recovery validation remain outstanding.
- [x] Add deterministic SHA-256 release inventory generation and verification.
- [x] Reject symlinks, path traversal, missing files, unexpected files, and checksum/size mismatches.
- [x] Document release provenance, signature verification, offline installation, egress/DNS inspection, recovery, and evidence requirements.
- [ ] Package versioned application images, model artifacts, migrations, and runtime dependencies.
- [ ] Sign manifests using an established signing tool and verify against an independently distributed key.
- [ ] Test clean installation without internet access.
- [ ] Verify runtime egress restrictions and DNS behavior on a deployment host.
- [ ] Test backup, restore, and controlled offline updates.
- [ ] Publish deployment verification evidence.

## M7 — FDE case study

The case-study draft now has separate synthetic finance and healthcare workflow maps plus a repeatable demo runbook. These are engineering artifacts based on fictional corpora, not customer research or execution evidence. Workflow statements remain hypotheses until validated with real operators.
- [ ] Validate discovery assumptions through interviews with finance and healthcare operators.
- [x] Draft synthetic finance and healthcare workflow maps; [ ] validate them with design partners.
- [ ] Publish architecture, trade-offs, and security model.
- [ ] Publish measured benchmark and deployment results after M5/M6 evidence is available.
- [x] Prepare a repeatable synthetic finance and healthcare demonstration runbook; [ ] execute it on a documented host and capture evidence.
