# NYA Intelligence — customer discovery guide

> Use this guide for discovery interviews. No interviews have been conducted as part of this repository change. Do not record names, account numbers, patient details, internal policy contents, or other sensitive information in this repository.

## Interview objective

Understand one real document-driven workflow in a finance or healthcare organization before proposing automation. Focus on what the operator does today, where work slows down, who approves the result, and which security or deployment constraints are mandatory.

## Suggested 30-minute structure

| Time | Activity | Outcome |
|---|---|---|
| 0–3 min | Context and consent | Role, team, permission to take anonymized notes |
| 3–10 min | Recent real example | One specific task, from trigger to completion |
| 10–18 min | Current workflow | Systems, documents, handoffs, decisions, exceptions |
| 18–24 min | Risk and controls | Access, approvals, audit, retention, data location |
| 24–28 min | Success criteria | Baseline and measurable improvement |
| 28–30 min | Playback | Correct misunderstandings and agree on follow-up |

## Core questions

Ask about a recent example rather than hypothetical future features.

1. Tell me about the last time you needed to find an internal policy or procedure to complete your work.
2. What triggered the task, and what did you do first?
3. Where did you look for the document?
4. How did you know you had the current approved version?
5. What happened when search did not find the answer?
6. Who else became involved, and why?
7. What must be checked before you can act on the information?
8. What information should the person doing this task never be allowed to see?
9. What evidence must be retained for an audit?
10. How often does this task happen, and how long does it usually take?
11. What would make a faster answer unsafe or unacceptable?
12. What measurable change would make a new workflow worth adopting?

## Finance follow-up prompts

Use only if the participant works in a relevant finance workflow:

- Which policy families are consulted most often: expenses, procurement, retention, compliance, or operations?
- Does the answer need approval from compliance, legal, risk, or a manager?
- Are loan or customer documents handled as part of the workflow? If so, is the need extraction for human review or a decision? NYA Intelligence must not make autonomous creditworthiness or lending decisions.
- How are document versions, effective dates, and superseded policies handled?
- Which workspace, role, or document-level access boundaries apply?

## Healthcare administration follow-up prompts

Use only for administrative workflows:

- Is the task related to HR, procurement, finance, facilities, or institutional policy?
- Which documents are approved sources, and who owns them?
- How are policy updates communicated to staff?
- Which teams should be able to access each document?
- Does the workflow touch patient-specific or clinical information? If yes, do not collect examples or data for this prototype. Clinical decision support is outside the product scope.

## Workflow mapping worksheet

Complete one worksheet per workflow. Use anonymized labels only.

| Field | Notes |
|---|---|
| Workflow name | |
| Organization type | Finance / healthcare administration / other |
| Primary operator role | |
| Trigger | |
| Inputs and source systems | |
| Current steps | |
| Handoffs and approvers | |
| Decision points | |
| Exceptions and failure paths | |
| Documents and owners | |
| Access boundaries | |
| Audit and retention requirements | |
| Data residency / network constraints | |
| Current time and frequency | |
| Error or rework rate, if known | |
| Desired outcome | |
| Evidence needed to verify improvement | |

## Evidence quality

Label every note as one of:
- **Observed:** directly seen during a workflow walkthrough.
- **Reported:** described by a participant but not observed.
- **Assumption:** currently unvalidated.
- **Constraint:** confirmed by an accountable security, legal, or IT owner.
- **Decision:** explicitly agreed by the relevant stakeholder.

Do not convert a reported pain point into a measured baseline. Do not use illustrative examples as customer evidence.

## Privacy and research hygiene

- Obtain consent before taking notes or recording.
- Prefer role-level descriptions over personal identifiers.
- Do not collect real documents, screenshots, credentials, customer records, or patient information.
- Store research notes in an approved private location, not this public repository.
- Bring only anonymized, approved workflow summaries into the case study.
- Ask the organization's security owner before discussing architecture details that may be sensitive.

## Exit criteria for M7 discovery

Discovery is ready for case-study use only when:
1. At least one relevant workflow has been walked through with an operator.
2. The current process, handoffs, exceptions, and source documents are mapped.
3. Access and audit constraints have been confirmed with the appropriate owner.
4. Baseline measures are either collected or explicitly marked unavailable.
5. The participant or organization has approved the anonymized summary for publication.

Until then, this guide is a research instrument, not evidence that discovery has happened.
