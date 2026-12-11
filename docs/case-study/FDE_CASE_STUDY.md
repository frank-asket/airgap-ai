# NYA Intelligence — Forward-deployed engineering case study

> **Status: engineering portfolio draft.** This case study is based on synthetic finance and healthcare scenarios and the current repository implementation. It is not evidence of a paying customer, completed customer discovery, a production deployment, or verified air-gapped operation. Workflow descriptions below are hypotheses to validate with real operators.

## 1. Executive summary

NYA Intelligence is an early-stage private enterprise document-intelligence platform designed for organizations that need to search and reason over internal documents while keeping application data and inference on infrastructure they control.

The initial target environments are financial-services operations and healthcare administration. The product focuses on permission-aware document ingestion, retrieval, source-grounded answers, auditability, and a path toward offline deployment.

The engineering problem is not simply adding a chat interface to documents. It is building a workflow that respects identity, workspace boundaries, document-level permissions, local runtime constraints, and the need to show where an answer came from.

## 2. Problem framing

### Finance — illustrative workflow hypothesis

Compliance and operations teams may need to locate the current policy or procedure across internal documents. Today, the assumed workflow involves manually searching folders, asking colleagues, and checking source documents before acting.

Potential tasks:
- Find the current expense, procurement, or retention policy.
- Retrieve the exact section that supports a compliance response.
- Identify which document and version supports an operational answer.
- Extract fields from submitted documents for human review.

Out of scope:
- Autonomous credit approval or creditworthiness decisions.
- Replacing compliance sign-off or legal review.

### Healthcare — illustrative workflow hypothesis

Hospital administration teams may need to find approved internal procedures across HR, procurement, and institutional policy documents.

Potential tasks:
- Locate an approved procurement or HR procedure.
- Find the source section and document owner for an administrative question.
- Compare procedure versions for a human administrator.
- Retrieve institutional guidance without exposing documents across teams.

Out of scope:
- Diagnosis, treatment recommendations, medication dosage, triage, or clinical decision-making.

## 3. Discovery assumptions to validate

These are hypotheses, not interview findings:

1. Staff lose time locating the latest approved internal policy.
2. Search results need to respect workspace, role, ownership, and document-level access.
3. Answers without a source passage are not acceptable for regulated workflows.
4. Some organizations require inference and document processing to remain on customer-controlled infrastructure.
5. IT and security teams need a clear inventory of models, images, dependencies, outbound network behavior, and update artifacts.
6. Administrators need predictable document deletion, backup, restore, and recovery behavior.

Validation plan:
- Interview compliance and operations staff at financial institutions.
- Interview hospital administrators, procurement staff, and HR operators.
- Observe the current document lookup process rather than relying only on stated preferences.
- Record task frequency, time-to-answer, source-verification steps, access boundaries, and escalation paths.
- Confirm infrastructure, identity, data residency, and offline requirements with IT/security owners.
- Replace or reject each assumption based on evidence.

## 4. Workflow map

### Document onboarding

1. An authenticated writer uploads a PDF.
2. The API checks role, upload limits, workspace quota, and file type.
3. The file is scanned before parsing. Scanner failure or a non-clean verdict fails closed.
4. PDF extraction runs in a separate constrained parser container.
5. Text is chunked and embedded through the configured local inference adapter.
6. The document, chunks, permissions, and audit event are persisted.
7. A document administrator can review access and sharing rules.

### Question answering

1. An authenticated user submits a question.
2. The API derives workspace and subject identity from the verified token.
3. Retrieval applies workspace and document ACL filters before returning snippets.
4. The API checks retrieval relevance and abstains when evidence is too weak.
5. The local model receives the question and authorized snippets as untrusted data.
6. The API validates citation identifiers and returns the answer with cited source records.
7. The operation is audited without storing question or document contents in audit metadata.

Citation identifier validation is a mechanical safeguard. It does not prove that every answer claim is semantically entailed by its cited passage. Human review and labelled evaluation remain necessary.

## 5. Architecture and trade-offs

Current implementation direction:
- FastAPI modular monolith for the API and workflow orchestration.
- PostgreSQL with pgvector for document metadata, ACLs, audit records, and vector retrieval.
- Ollama adapter for local model inference and embeddings.
- Local PDF extraction and a dedicated parser container.
- Keycloak-based OIDC integration for development and test environments.
- Docker Compose for a reproducible development topology.
- ClamAV scanning before parsing and indexing.
- Durable cleanup outbox and worker for file deletion retries.

Why a modular monolith:
- Keeps deployment and operations simpler while the product and workflows are still being validated.
- Avoids premature service boundaries and distributed failure modes.
- Preserves clear module boundaries so components can be separated later when evidence justifies it.

Key trade-offs:
- Local inference improves control but requires hardware-aware model selection and performance measurement.
- Vector retrieval helps semantic search but does not guarantee factual correctness.
- Citation IDs can be validated mechanically, but semantic grounding needs human evaluation.
- Docker network configuration is not proof of a physically or logically isolated deployment.
- The bundled Keycloak development profile is not a production identity configuration.

## 6. Security model

Security is enforced before retrieval, not only in the user interface:
- RS256 OIDC token validation with issuer, audience, expiry, and required claims.
- Workspace identity derived from verified claims.
- Role-based access plus document ownership and ACL checks.
- Fail-closed malware scanning.
- Isolated, resource-limited PDF parsing.
- Append-oriented audit events with restricted database roles.
- Prompt-injection handling that treats retrieved documents as untrusted data.
- Synthetic data only during development.

Residual risks and evidence gaps:
- Production identity lifecycle, key rotation, and independent security review.
- Protected external audit export.
- Model and dependency provenance, license review, and artifact verification.
- Semantic citation correctness and prompt-injection evaluation.
- Actual disconnected installation, DNS/egress capture, and offline recovery evidence.

## 7. Evaluation plan

Do not publish performance claims until the following have been measured against pinned model and runtime versions:

| Area | Measure |
|---|---|
| Retrieval | Hit rate, MRR, source recall |
| Grounding | Human-judged citation correctness and claim entailment |
| Safety | Unsupported-question abstention and prompt-injection resistance |
| Performance | p50/p95 latency, throughput, memory and CPU/GPU use |
| Reliability | Model restart recovery, interrupted ingestion, worker recovery |
| Deployment | Clean offline installation, DNS/egress observations, backup/restore, offline update and rollback |

The existing evaluation harness is an initial test scaffold. It is not a completed benchmark.

## 8. Demonstration plan

Detailed artifacts:
- [Synthetic workflow maps](WORKFLOW_MAPS.md) for finance expense-policy lookup and healthcare procurement-procedure lookup.
- [Repeatable demonstration runbook](DEMO_RUNBOOK.md) with synthetic identities, expected outcomes, negative tests, and an evidence capture sheet.

Use only the fictional Northstar Community Bank and Harborview Teaching Clinic corpora:
- Finance demonstration: a policy lookup with an authorized user, a user without a grant, and a cross-workspace user.
- Healthcare administration demonstration: retrieval of an approved HR or procurement procedure with source citations.
- Negative demonstration: ask an unsupported clinical question and show that the system abstains.
- Security demonstration: show that unauthorized documents do not appear in retrieved snippets or citations.

Never use real patient, customer, account, or production documents in the public demo.

## 9. Evidence required before publication

- Completed discovery interviews and validated workflow maps.
- A pinned local model benchmark with human-reviewed answers and citations.
- Recovery tests for model restart and interrupted ingestion.
- A signed release verified using a separately distributed public key.
- A disconnected installation on a documented target host.
- DNS, firewall, and outbound traffic evidence from that host.
- Backup/restore and offline update/rollback results.
- Independent security review appropriate to the intended deployment.

Until this evidence exists, describe NYA Intelligence as an engineering prototype with offline-deployment foundations, not as a production-ready or air-gapped platform.

## 10. Next engineering sequence

1. Pass the M6 CI type check and full test suite.
2. Complete M5 local-model evaluation and reliability tests.
3. Exercise the release packager and Cosign helper with real, ephemeral test keys in CI.
4. Run the M6 disconnected-host verification protocol.
5. Validate finance and healthcare workflow hypotheses with design partners.
6. Publish the case study only after benchmark and deployment evidence is available.
