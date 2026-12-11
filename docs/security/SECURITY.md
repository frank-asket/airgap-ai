# Security posture

## Current status

This repository is an early scaffold. It is **not production-ready**, and air-gapped operation has not been implemented or verified.

## Data handling

- Use synthetic or explicitly approved non-sensitive data during development.
- Never commit credentials, customer records, patient information, financial account data, or production documents.
- Keep secrets outside source control and rotate any credential that is accidentally exposed.
- Define retention and deletion behavior before ingesting organizational data.

## Application security requirements

- Enforce authentication and authorization on every protected API operation.
- Apply document-level authorization before retrieval and before returning citations or snippets.
- Treat uploaded files and retrieved text as untrusted.
- Validate file type, size, parser behavior, and storage paths.
- The current document API uses one configured operator key. It is a local bootstrap control, not per-user authentication or tenant isolation. Workspace IDs supplied in request headers are filters only and must not be trusted as identity claims.
- Do not expose document endpoints beyond a trusted local environment. Use only synthetic data until M3 OIDC, RBAC, document ACLs, malware scanning, and audit events are implemented and tested.
- PDF parsing currently runs with bounded file size and page count, but parser sandboxing and malware scanning are not yet implemented.
- Defend against prompt injection; retrieved content must never override system policy.
- Log security-relevant events without logging sensitive document contents or secrets.
- Pin dependencies and container images; maintain a vulnerability review process.

## Offline / air-gap verification

Do not describe a deployment as air-gapped until all of the following are evidenced:

1. Runtime containers have no permitted external egress.
2. DNS and outbound connection attempts are blocked and monitored.
3. Inference, embeddings, application assets, identity, and telemetry work without external services.
4. A clean installation succeeds from a controlled offline bundle.
5. Model and image artifacts have verified checksums and trusted signatures.
6. The system continues to operate after disconnection from the internet.
7. Update and recovery procedures are documented and tested.

## Reporting

For suspected vulnerabilities, contact the repository owner privately. Do not publish secrets, personal data, or exploit details in public issues.
