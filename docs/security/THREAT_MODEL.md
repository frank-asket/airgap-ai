# NYA Intelligence threat model (initial)

## Scope

This threat model covers the current API, local Keycloak integration, PostgreSQL/pgvector, uploaded PDF storage, Ollama adapter, and Docker Compose development topology. It is an initial engineering model, not a penetration-test report or certification.

## Assets

- Document originals, extracted text, chunks, embeddings, and metadata.
- Workspace identity, user subjects, roles, and document ACLs.
- OIDC signing keys and access tokens.
- Database credentials, Keycloak bootstrap credentials, and model artifacts.
- Audit events and operational configuration.

## Trust boundaries

1. **Client to API:** all protected routes require an OIDC access token. TLS is required outside local development.
2. **API to identity provider:** API retrieves signing keys from the configured JWKS endpoint. Issuer and audience are fixed by deployment configuration.
3. **API to database:** workspace and subject predicates are applied in SQL. Database credentials are privileged and must not be exposed to clients.
4. **API to file storage:** uploaded files are untrusted and stored under generated identifiers.
5. **API to inference runtime:** retrieved text and user prompts are untrusted input to the model. The model is not an authorization boundary.
6. **Operator to deployment:** Compose files, environment variables, realm imports, migrations, images, and model bundles are part of the trusted computing base.

## Threats and controls

| Threat | Current control | Residual risk |
|---|---|---|
| Forged or expired bearer token | RS256 signature, issuer, audience, expiry, and required-claim validation | Signing-key rotation and identity-provider availability need operational testing |
| Caller changes workspace header | Workspace is taken from the verified workspace_id claim | A compromised identity provider can issue incorrect claims |
| Cross-workspace document access | Workspace predicate in search and mutations | Database owner/superuser can bypass application policy |
| User reads another user's document | Owner/ACL predicate in retrieval SQL before snippets are returned | ACL administration and subject lifecycle need review |
| Unauthorized re-index/delete | Role check plus ownership/ACL predicate in mutation SQL | Storage/database dual-write failure needs recovery handling |
| Audit record tampering | Append-only trigger rejects row UPDATE/DELETE | Database owner can disable triggers or truncate; protected external export is not implemented |
| Malicious or malformed PDF | Fail-closed ClamAV scan before parsing/indexing; 10 MiB, 500-page and extracted-text limits; child-process CPU, address-space, file-size, descriptor and wall-clock limits | Parser runs in a dedicated internal-network container with CPU, memory, PID and filesystem restrictions; a 1 GiB per-workspace quota and five uploads per user per minute are enforced. Legacy document sizes must be inventoried before uploads resume in an existing workspace. ClamAV signature freshness and live scanner integration tests remain outstanding |
| Prompt injection in retrieved text | Documents are treated as untrusted data by product policy | Model-specific prompt-injection evaluation is not implemented |
| Credential leakage | Secrets are environment-provided and excluded from examples as placeholders | Secret rotation and production secret manager integration are not implemented |
| Network egress from runtime | No air-gap claim is made | Firewall/DNS/packet verification is outstanding |

## Security invariants

- Never use request-supplied workspace IDs as tenant identity.
- Apply authorization before returning document titles, snippets, chunk IDs, or citations.
- Repeat authorization inside state-changing SQL statements.
- Never log document contents, prompts, tokens, or secrets in audit metadata.
- Do not use real patient, customer, or financial data in development.
- Treat the Keycloak development profile as local-only.

## Required before production

- Harden Keycloak, use TLS, and protect signing keys and bootstrap credentials.
- Export audit events to protected, independently administered storage. The API role has INSERT-only access; a separate read-only audit-reader role is available. The privileged database owner remains outside the API container.
- Add a durable storage-deletion outbox and recovery worker so filesystem cleanup can be retried after database commit.
- Export audit events to protected, independently administered storage.
- Verify ClamAV daemon startup, signature freshness, scan verdicts, and scanner outage behavior in a Docker runtime.
- Inventory byte sizes for documents that predate the quota migration before enabling uploads in those workspaces.
- Add identity-provider outage, key rotation, token replay, ACL revocation, and tenant-isolation tests.
- Complete independent threat review and penetration testing.
- Verify offline install, egress blocking, DNS behavior, and disconnected inference separately.