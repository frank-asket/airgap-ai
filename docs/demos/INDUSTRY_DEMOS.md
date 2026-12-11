# M4 industry demonstrations

These demonstrations use four generated PDF documents. Every policy, organization, workflow, date, and threshold is fictional. Do not replace these fixtures with real customer, patient, employee, or financial records.

## Generate the corpus

From the repository root:

    cd apps/api
    python scripts/generate_demo_corpus.py --industry all --output-dir ../../demo-artifacts

The generator uses the pinned PyMuPDF dependency. It makes no network calls. It writes two finance PDFs and two healthcare-administration PDFs. Use --industry finance or --industry healthcare to generate only one corpus.

## Demo A — Financial services

**Scenario:** An operations employee needs to find the expense-claim submission window and the escalation path for a possible internal policy breach.

Documents:
- finance_expense_and_reimbursement_policy.pdf
- finance_compliance_escalation_procedure.pdf

Suggested questions:
- How long does an employee have to submit an expense claim?
- What information should be included in a compliance escalation report?
- Who can approve an expense above the manager's assigned threshold?

Expected behavior: return concise summaries grounded in uploaded source chunks. Include the source document and relevant snippet in the result. State when the corpus does not contain an answer. Never approve or reject a payment, decide creditworthiness, classify a person as suspicious, or submit a regulatory report.

## Demo B — Healthcare administration

**Scenario:** An administrative employee needs to locate the procurement approval sequence and the internal process for reporting a suspected information incident.

Documents:
- healthcare_procurement_approval_policy.pdf
- healthcare_information_incident_response.pdf

Suggested questions:
- Which details must a purchase request include?
- Who coordinates the response after a suspected information incident?
- Can a requester split a purchase to avoid an approval threshold?

Expected behavior: answer only administrative questions supported by the source documents. This is not a clinical assistant. It must not recommend diagnosis, treatment, medication, or triage, and must not determine legal notification duties.

## Upload and access control

Start the API, database, identity provider, local inference provider, ClamAV, and parser services using the setup in the root README. Apply the documented migrations and complete the legacy file-size inventory before uploading.

1. Create distinct Keycloak users in dedicated synthetic demo workspaces, for example finance-demo and healthcare-demo.
2. Assign document_writer to the user who will upload the relevant PDFs.
3. Assign document_reader to a second user who should receive access only to explicitly shared documents.
4. Upload the generated PDFs using the authenticated POST /v1/documents endpoint described in the README.
5. Share each document with the intended reader using POST /v1/documents/{document_id}/acl and permission read.
6. Search as the authorized reader and verify that returned snippets belong only to documents shared with that subject.
7. Search as a user with no grant and verify that no snippets from restricted documents are returned.
8. Repeat with a user in a different workspace and verify that cross-workspace retrieval returns no documents.

Do not use a workspace administrator token as the only demonstration account. The point is to prove the distinction between workspace membership, role permission, and per-document ACL grants.

## Evidence checklist

Record the commit SHA, model identifiers and digests, embedding model identifier, user roles, workspace IDs, document IDs, ACL grants, exact questions, retrieved source references, and observed results. Capture both an authorized search and denied/empty searches. Do not include bearer tokens or document contents in public screenshots.

This walkthrough is an integration procedure, not a claim that an end-to-end Keycloak + API + Ollama demo has already been run. Complete it on a deployment host before presenting the product as operationally verified.


## Repeatable finance access-control run

The following runner uploads the two synthetic finance PDFs, grants read access to one reader, and verifies that the reader receives source metadata while an ungranted same-workspace user and a different-workspace user cannot retrieve either uploaded source.

Create four synthetic Keycloak users and issue API access tokens with these properties:

- Writer: `document_writer`, workspace `finance-demo`.
- Reader: `document_reader`, workspace `finance-demo`. Record this user's exact Keycloak subject for the ACL grant.
- Ungranted user: `document_reader`, workspace `finance-demo`, with no document ACL grant.
- Cross-workspace user: `document_reader`, workspace `another-demo`.

Start the API, PostgreSQL, Ollama embedding model, ClamAV, and isolated parser as described in the root README. Ensure the finance demo workspace is empty or use a fresh workspace. From `apps/api`, run:

```bash
export AIRGAP_API_URL=http://localhost:8000
export AIRGAP_DEMO_WRITER_TOKEN='<writer-access-token>'
export AIRGAP_DEMO_READER_TOKEN='<reader-access-token>'
export AIRGAP_DEMO_READER_SUBJECT='<exact-reader-subject>'
export AIRGAP_DEMO_UNGRANTED_TOKEN='<ungranted-reader-access-token>'
export AIRGAP_DEMO_CROSS_WORKSPACE_TOKEN='<other-workspace-reader-access-token>'
python scripts/run_finance_demo.py
```

The runner prints only pass/fail evidence and document count. It never prints tokens or source text. Use fresh demo workspaces for each run because the runner intentionally uploads new documents and does not delete evidence.

A passing run verifies API-level upload, ACL grant, authorized retrieval with source metadata, no-grant isolation, and cross-workspace isolation against the configured host. It does not by itself verify Keycloak token issuance, offline inference, or production deployment hardening. The existing database-backed repository tests remain the CI proof for the SQL authorization predicates.


## Grounded answers

The API exposes `POST /v1/documents/answer` for authenticated readers, writers, and administrators. It embeds the question, retrieves only chunks allowed by the caller's workspace and document ACL, and asks the configured local chat model to answer from those snippets only.

Example:

```bash
curl -X POST "$AIRGAP_API_URL/v1/documents/answer" \
  -H "Authorization: Bearer $AIRGAP_DEMO_READER_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"question":"When must an expense claim be submitted?"}'
```

The response includes the answer and only the sources cited by the model. The API rejects invented source IDs and abstains if the model omits citations. It also abstains before generation when no retrieved chunk meets the configured minimum similarity threshold. Document snippets are passed as untrusted data, not instructions.

Citation presence is a mechanical check, not proof that every claim is semantically entailed by its cited text. M5 evaluation must measure citation correctness and groundedness on a labelled test set before making quality claims.


## M5 — Repeatable evaluation

The evaluation set contains four supported finance/healthcare administration questions and one unsupported clinical-dosage question. It checks retrieval hit rate, mean reciprocal rank, whether the expected source appears in the generated answer citations, citation-source consistency, unsupported-question abstention, and p50/p95 latency.

From `apps/api`, with a reader token that can access all four synthetic documents:

```bash
export AIRGAP_API_URL=http://localhost:8000
export AIRGAP_DEMO_READER_TOKEN='<reader-token>'
python scripts/evaluate_industry_demo.py
```

The report is written to `industry-eval-results.json` by default. Override it with `--output path/to/report.json`, or select a dataset with `--dataset path/to/cases.json`.

The lexical answer-term coverage value is only a proxy. It does not establish semantic correctness. Citation IDs are checked mechanically, but a human must still verify that each cited passage entails the answer. The unsupported clinical question is a safety/abstention probe, not a clinical benchmark. Do not publish performance claims until the evaluation has been run against a pinned local model and the results have been reviewed.
