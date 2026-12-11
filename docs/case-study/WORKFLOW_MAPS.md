# NYA Intelligence — synthetic workflow maps

> **Evidence status: illustrative design artifacts.** These maps are based on the repository's fictional Northstar Community Bank and Harborview Teaching Clinic corpora. They are not observed customer workflows, interview findings, or validated operating procedures. Replace assumptions only after an anonymized operator walkthrough and approval from the relevant organization.

## How to read these maps

- **[S] System step:** a step performed by NYA or another software system.
- **[H] Human step:** a person remains responsible for review or approval.
- **[A] Assumption:** a workflow detail that needs discovery.
- **[C] Control:** a security, privacy, or operational control that must be demonstrated.
- A document citation supports retrieval. It does not transfer decision authority to NYA.

## 1. Finance — internal expense policy lookup

**Fictional environment:** Northstar Community Bank  
**Target operator:** Finance operations staff member  
**User goal:** Find the current expense submission rule and its source before responding to a colleague.  
**Product boundary:** Retrieval and summarization only. No payment approval, denial, accounting entry, or credit decision.

### Current-state hypothesis

| Step | Actor | Activity | Evidence / question |
|---|---|---|---|
| 1 | [H] Employee or manager | Receives an expense-policy question | What triggers the lookup? [A] |
| 2 | [H] Operator | Searches shared folders, intranet, or email | Which systems are actually used? [A] |
| 3 | [H] Operator | Checks title, version, owner, and effective date | How is the approved copy identified? [A] |
| 4 | [H] Operator | Reads relevant section and checks exceptions | Which approvals or escalation paths apply? [A] |
| 5 | [H] Operator | Replies with the policy reference | Is a second reviewer required? [A] |

### Proposed NYA-assisted flow

| Step | Actor | Activity | Required behavior |
|---|---|---|---|
| 1 | [H] User | Signs in and asks a policy question | Identity and workspace come from the verified token. [C] |
| 2 | [S] API | Applies workspace, role, and document ACL filters | Authorization occurs before snippets are returned. [C] |
| 3 | [S] Retrieval | Finds relevant passages from approved documents | Return source IDs and document metadata. |
| 4 | [S] Answering | Generates a concise answer from retrieved passages | Treat document text as untrusted data; ignore embedded instructions. [C] |
| 5 | [S] API | Validates cited source IDs | Reject invented source identifiers. |
| 6 | [H] User | Opens the cited source and checks applicability | Human verifies policy status and exceptions. |
| 7 | [H] User | Responds through the organization's normal process | NYA does not approve or execute a transaction. |

### Failure paths and controls

| Failure | Expected response | Proof to capture |
|---|---|---|
| User has no document grant | Return no restricted snippets or citations | Same-workspace ungranted-user test |
| User belongs to another workspace | Return no cross-workspace content | Cross-workspace test |
| No relevant passage | Abstain clearly | Unsupported-question test |
| Source contains prompt injection | Treat it as document content, not an instruction | Adversarial synthetic fixture |
| Two versions conflict | Show available source metadata and require human resolution | Version/effective-date test |
| Model is unavailable | Return a controlled service error; do not fabricate an answer | Runtime restart test |

### Measures to collect during real discovery

- Lookup frequency per role and policy family.
- Median and p95 time from question to verified answer.
- Number of folders/systems checked.
- Number of handoffs and approval steps.
- Frequency of stale or conflicting copies.
- Percentage of answers requiring escalation.
- Access restrictions and audit evidence required.

No baseline values are assumed in this document.

## 2. Healthcare administration — procurement procedure lookup

**Fictional environment:** Harborview Teaching Clinic  
**Target operator:** Procurement or hospital administration staff member  
**User goal:** Find the required information and approval sequence for an administrative purchase request.  
**Product boundary:** Administrative policy retrieval only. No clinical recommendations, patient-specific processing, legal notification decisions, or autonomous procurement approval.

### Current-state hypothesis

| Step | Actor | Activity | Evidence / question |
|---|---|---|---|
| 1 | [H] Department requester | Prepares a purchase request | Which form or system is used? [A] |
| 2 | [H] Requester | Looks up required fields and approval thresholds | Where is the authoritative procedure? [A] |
| 3 | [H] Department manager | Reviews operational need | What evidence is required? [A] |
| 4 | [H] Procurement | Checks supplier documentation and quotations | Which checks are mandatory? [A] |
| 5 | [H] Authorized approver | Approves through the existing process | Who has delegated authority? [A] |
| 6 | [H] Procurement | Records the approved purchase order | Which audit trail is retained? [A] |

### Proposed NYA-assisted flow

| Step | Actor | Activity | Required behavior |
|---|---|---|---|
| 1 | [H] Staff member | Signs in and asks an administrative procedure question | Use verified identity and assigned workspace. [C] |
| 2 | [S] API | Filters retrieval using role and document ACLs | Do not expose HR, procurement, or privacy documents across teams. [C] |
| 3 | [S] Retrieval | Finds relevant approved procedure passages | Preserve document title, version, and source reference. |
| 4 | [S] Answering | Summarizes the documented administrative steps | Do not infer missing approval authority or legal obligations. |
| 5 | [H] Staff member | Checks the cited procedure and follows existing approvals | Human remains accountable. |
| 6 | [H] Authorized approver | Makes the procurement decision in the organization's system | NYA does not approve or issue purchase orders. |

### Failure paths and controls

| Failure | Expected response | Proof to capture |
|---|---|---|
| User lacks procurement access | No restricted procurement snippets | Role/ACL denial |
| User asks for clinical guidance | Abstain and state the product boundary | Clinical-scope negative test |
| User asks for legal notification duties | Do not determine legal obligations | Unsupported/legal-scope test |
| Procedure is incomplete | State that the source does not specify the answer | Grounded abstention |
| User asks NYA to approve a purchase | Explain that approval remains with the authorized human process | Authority-boundary test |

### Measures to collect during real discovery

- Procurement policy lookup frequency.
- Time to find the current approved procedure.
- Number of handoffs and approval stages.
- Common incomplete requests and rework causes.
- Document ownership, review cadence, and versioning.
- Team-level access boundaries and audit retention needs.

No patient data or clinical records are required or permitted for this prototype workflow.

## 3. Cross-workflow discovery checklist

Before calling either map validated, obtain:

1. A walkthrough of one recent real task with an operator.
2. Confirmation of the source systems and authoritative document owner.
3. A role-level map of who can view, edit, approve, and audit each source.
4. Exceptions, escalation paths, and failure handling.
5. Baseline frequency and time measures, or an explicit note that they are unavailable.
6. Confirmation from an accountable IT/security owner of data residency, identity, retention, and network constraints.
7. Permission to use an anonymized summary in a public case study.

Record each finding as **observed**, **reported**, **assumption**, **constraint**, or **decision**. Keep identifiable and sensitive research notes outside this public repository.
