# Roadmap

Status at repository initialization: **M0 foundation scaffold started**. A checked box means implemented and verified, not merely planned.

## M0 — Repository and engineering foundation
- [x] Establish product scope and repository conventions.
- [x] Add initial architecture and security documentation.
- [x] Add minimal FastAPI application and health test.
- [x] Add Docker development entry point.
- [ ] Add CI, linting, type checking, and dependency lock strategy.
- [ ] Review scaffold on a clean machine.

## M1 — Local inference runtime
- [ ] Add inference adapter and runtime health/readiness checks.
- [ ] Integrate local Ollama runtime through an opt-in Compose profile.
- [ ] Pin model identifiers and document model licensing.
- [ ] Add smoke tests proving inference works with external network disabled.
- [ ] Record hardware, memory, latency, and throughput baselines.

## M2 — Private document intelligence
- [ ] Add PostgreSQL and pgvector.
- [ ] Add upload validation and safe document storage.
- [ ] Implement extraction, chunking, local embeddings, and indexing.
- [ ] Implement permission-filtered retrieval and source citations.
- [ ] Add document deletion and re-indexing workflows.
- [ ] Evaluate retrieval quality using synthetic datasets.

## M3 — Enterprise security
- [ ] Integrate local OIDC identity provider.
- [ ] Implement server-side RBAC and document-level authorization.
- [ ] Add append-oriented audit events.
- [ ] Add upload limits, content validation, and prompt-injection defenses.
- [ ] Add threat model and security test suite.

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
