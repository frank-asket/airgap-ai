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
- Protected API routes require RS256 OIDC access tokens. The API validates signature against the configured JWKS endpoint, issuer, audience, expiry, subject, workspace claim, and role claim. Missing OIDC configuration fails closed.
- Workspace identity is derived from the verified `workspace_id` claim, never from a caller-controlled header.
- Document reads are filtered by workspace and by owner/document ACL before snippets are returned. Re-index and delete repeat authorization checks in their database mutations.
- Roles are `document_reader`, `document_writer`, and `document_admin`. The administrator role is workspace-scoped by the signed workspace claim.
- The `audit_events` table records actor, workspace, action, resource reference, and limited metadata. A database trigger rejects update/delete attempts.
- The bundled Keycloak `start-dev` profile is for local development only. It is not a production identity configuration.
- Do not expose document endpoints beyond a trusted local environment. Use synthetic data until production identity hardening and an independent security review are complete.
- Uploads are scanned by the local ClamAV daemon before parsing and indexing. Scanner unavailability, protocol errors, and non-clean verdicts fail closed.
- PDF parsing runs in a separate child process with CPU, address-space, file-size, descriptor, and wall-clock limits. This is process-level containment, not a complete OS/container sandbox; a dedicated network-isolated parser container remains outstanding.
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
