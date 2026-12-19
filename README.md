# NYA Intelligence

**Private enterprise AI. Deployed on your infrastructure.**

NYA Intelligence is a local-first, on-premise AI platform for organizations that need document intelligence and AI-assisted workflows while retaining control over their data and runtime environment.

The initial demonstrations target:

- **Financial services:** internal policy and procedure search, compliance knowledge retrieval, and document operations.
- **Healthcare:** administrative policy search, procurement and HR knowledge, and controlled access to approved institutional documents.

> **Security status:** Air-gapped operation is a design goal, not yet a verified property of this software. A local model or Docker deployment alone does not prove network isolation. Do not use real patient, customer, payment-card, or other sensitive production data until security controls and deployment isolation have been independently assessed.

## Product principles

1. **Local by default:** inference, embeddings, retrieval, and application data run within the deployment environment.
2. **No hidden cloud dependency:** external services must be explicit, optional, and disabled in the offline profile.
3. **Evidence-grounded answers:** responses should cite retrieved source documents and disclose when evidence is insufficient.
4. **Authorization before retrieval:** document access controls must be enforced server-side, not only in the UI.
5. **Operational transparency:** model versions, configuration, audit events, and evaluation results are observable.
6. **Reproducible deployment:** installation and updates should be versioned, checksummed, and testable without internet access.

## Initial architecture

- **Web:** Next.js + TypeScript
- **API:** FastAPI + Python
- **Inference:** Ollama-compatible local runtime
- **Storage:** PostgreSQL + pgvector
- **Document processing:** local PDF extraction, chunking, embeddings, and indexing
- **Development:** Docker Compose
- **Identity:** local Keycloak OIDC provider with signed workspace and role claims

See the [FDE case study draft](docs/case-study/FDE_CASE_STUDY.md) for the current workflow hypotheses, architecture, trade-offs, and evidence gaps. The case study is explicitly based on synthetic scenarios, not customer deployment.

See [Architecture](docs/architecture/overview.md), [Roadmap](docs/ROADMAP.md), [Security](docs/security/SECURITY.md), the [synthetic finance and healthcare demo guide](docs/demos/INDUSTRY_DEMOS.md), and the [offline deployment verification guide](docs/deployment/OFFLINE_DEPLOYMENT.md).

## Repository layout

```text
apps/
  api/                 FastAPI application and inference adapter
  web/                 Next.js web interface
docs/
  architecture/        System design
  decisions/           Architecture decision records
  security/            Security model and verification
infra/
  docker/              Local development infrastructure
tests/                 Automated tests
.env.example
docker-compose.yml
```

## Quick start: API only

Requirements: Docker Engine and Docker Compose plugin.

```bash
cp .env.example .env
docker compose up --build
curl http://localhost:8000/health
```

The API can run without a model. `/health` reports process health only; it does not imply that inference is ready.

## Start local inference

Ollama is an opt-in Compose profile. It is not started by the default API-only command.

1. Set the model names in `.env` after choosing models appropriate for the host's memory and storage:

   ```dotenv
   OLLAMA_CHAT_MODEL=<your-chat-model>
   OLLAMA_EMBEDDING_MODEL=<your-embedding-model>
   ```

2. Start the API and Ollama:

   ```bash
   docker compose --profile identity --profile inference up --build -d
   ```

3. Pull model artifacts explicitly. This step requires network access and can consume significant disk space:

   ```bash
   docker compose exec ollama ollama pull <your-chat-model>
   docker compose exec ollama ollama pull <your-embedding-model>
   ```

4. Check readiness and send a test prompt:

   ```bash
   curl http://localhost:8000/ready
   curl -X POST http://localhost:8000/v1/chat \
     -H 'Authorization: Bearer <access-token>' \
     -H 'Content-Type: application/json' \
     -d '{"prompt":"Reply with the words NYA Intelligence is running."}'
   ```

5. Generate embeddings (requires `OLLAMA_EMBEDDING_MODEL`):

   ```bash
   curl -X POST http://localhost:8000/v1/embeddings \
     -H 'Authorization: Bearer <access-token>' \
     -H 'Content-Type: application/json' \
     -d '{"input":"A synthetic internal policy document."}'
   ```

Ollama is not published on a host port. The API calls it over the private Compose network. Do not expose the Ollama API directly to untrusted networks.

### Model selection and licensing

No model is selected or downloaded by default. Choose a model only after checking the host's available RAM, disk, expected context length, hardware acceleration, and the model's current license and usage restrictions. Record the exact model tag and digest for reproducible deployments. Model tags and licenses can change; verify them at selection time.

## API behavior

- `GET /health`: process liveness; no dependency checks.
- `GET /ready`: checks Ollama reachability, both configured models, and PostgreSQL plus pgvector when a database URL is configured.
- `POST /v1/chat`: non-streaming chat completion through the configured local provider (OIDC required).
- `POST /v1/embeddings`: local embeddings through the configured embedding model (OIDC required).
- `POST /v1/documents`: upload and index a text-based PDF.
- `GET /v1/documents/search`: workspace-scoped vector search with source snippets.
- `POST /v1/documents/{document_id}/reindex`: re-extract and re-embed a stored PDF using the currently configured embedding model.
- `DELETE /v1/documents/{document_id}`: transactionally remove a document and enqueue its stored file for asynchronous cleanup.

### Local OIDC and document access

M3 replaces the shared API key with Keycloak-issued OIDC access tokens. Start the local identity provider and API:

```bash
cp .env.example .env
# Set unique POSTGRES_PASSWORD, POSTGRES_APP_PASSWORD, and POSTGRES_AUDIT_READER_PASSWORD values.
# DATABASE_URL must use airgap_app; admin and audit-reader URLs stay out of the API container.
# Set KEYCLOAK_ADMIN_PASSWORD to a strong local secret.
# Keep the OIDC issuer, audience and JWKS URL values from .env.example.
docker compose --profile identity --profile inference up --build -d
```

Keycloak imports the `airgap` realm from `infra/keycloak/airgap-realm.json` on first initialization. Open [Keycloak Admin](http://localhost:8080/admin), sign in with the bootstrap admin credentials from `.env`, select the `airgap` realm, and create users. For each user, set the `workspace_id` user attribute (for example, `finance`) and assign one or more realm roles:

- `document_reader`: search documents explicitly shared with the user.
- `document_writer`: upload documents and update/delete documents they own or can write.
- `document_admin`: manage all documents within the workspace in the verified token.

The imported `airgap-api` client uses authorization-code flow with PKCE S256. Its token mappers add the API audience, workspace ID, and realm roles. The API accepts RS256-signed access tokens only and validates issuer, audience, expiry, subject, workspace, and role claims. Never use ID tokens as API bearer tokens.

For an existing PostgreSQL volume, apply the new schema files as reviewed migrations before enabling the API. Keep `.env` populated with all three database passwords:

```bash
for migration in \
  infra/postgres/init/002_document_acl.sql \
  infra/postgres/init/003_audit_events.sql \
  infra/postgres/init/004_audit_truncate_guard.sql \
  infra/postgres/init/005_application_role.sql \
  infra/postgres/init/007_document_deletion_outbox.sql \
  infra/postgres/init/008_ingestion_limits.sql; do
  docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U airgap -d airgap < "$migration"
done
docker compose exec postgres bash /docker-entrypoint-initdb.d/006_configure_application_role.sh
```

The ingestion-limits migration adds a 1 GiB default workspace quota and a shared five-uploads-per-user-per-minute limit. Existing rows have unknown file sizes after migration, so uploads in a workspace with legacy documents fail closed until an operator inventories those files. With the environment loaded in the shell, run a dry validation and then apply the inventory:

```bash
set -a
. ./.env
set +a
docker compose run --rm -e DATABASE_ADMIN_URL="$DATABASE_ADMIN_URL" api \
  python -m app.documents.backfill_sizes
docker compose run --rm -e DATABASE_ADMIN_URL="$DATABASE_ADMIN_URL" api \
  python -m app.documents.backfill_sizes --apply
```

The inventory command checks canonical UUID filenames, rejects symlinks and non-regular files, and updates only rows whose byte size is still unknown. Back up the database and document volume before applying it.

The API connects as `airgap_app`. It can read, insert, and delete document records; its UPDATE grants are limited to the embedding-model field and ACL permission/grant metadata. It can insert audit events. It cannot read, update, delete, or truncate the audit table. `airgap_audit_reader` can read audit events but cannot access document tables or modify audit records. The privileged `DATABASE_ADMIN_URL` is reserved for migrations and database administration. Neither privileged URL is passed into the API container.

New empty volumes apply all initialization SQL automatically. The API does not trust a client-supplied workspace header; it derives workspace identity from the verified token.

Use an access token obtained through the configured OIDC authorization-code flow:

```bash
curl -X POST 'http://localhost:8000/v1/documents?title=Sample%20Policy' \
  -H 'Authorization: Bearer <access-token>' \
  -F 'file=@./synthetic-policy.pdf'

curl 'http://localhost:8000/v1/documents/search?q=retention%20policy' \
  -H 'Authorization: Bearer <access-token>'
```

Share a document with a specific subject using its OIDC `sub` claim:

```bash
curl -X POST 'http://localhost:8000/v1/documents/<document-id>/acl' \
  -H 'Authorization: Bearer <owner-or-admin-access-token>' \
  -H 'Content-Type: application/json' \
  -d '{"subject":"<recipient-subject>","permission":"read"}'
```

Use `permission: write` to grant document write access. Owners and workspace document administrators can grant or revoke ACL entries. The database filters search results by workspace and by document owner/ACL before snippets are returned. Re-indexing and deletion repeat the authorization predicate in their database mutation, rather than relying only on a prior API check.

New PDF uploads are capped at 10 MiB, limited to five uploads per user per minute, and constrained by a default 1 GiB per-workspace storage quota. The quota is enforced transactionally in PostgreSQL. Existing documents from before the quota migration have unknown sizes and must be inventoried/backfilled before that workspace can accept further uploads. PDF parsing runs in a separate container on an internal-only Docker network with CPU, memory, process-count, and read-only filesystem limits.

Document deletion now writes a durable cleanup job in the same transaction as document removal and its audit event. A separate `document-cleanup-worker` shares the document volume, claims jobs with PostgreSQL row locks and expiring leases, and retries transient filesystem failures with capped exponential backoff. File deletion is idempotent. Invalid storage keys are marked failed for operator review instead of being used as paths. The worker can be restarted or run in multiple replicas without claiming the same active job.

The append-only audit table records actor, workspace, action, resource reference, and limited metadata. Upload, re-index, ACL grant/revoke, and deletion events commit in the same PostgreSQL transaction as their corresponding mutations. Database triggers reject UPDATE, DELETE, and TRUNCATE. The API database role has INSERT-only access to this table and cannot inspect or alter audit records. The separate `airgap_audit_reader` role can inspect audit events but cannot alter them or read documents. Search events are recorded after the read query. This does not protect against a database owner or superuser, and independent audit export is not yet implemented. The table does not store document text, prompts, or bearer tokens.

Document ingestion accepts PDFs up to 10 MiB, 500 pages, 1 million extracted characters, and 1,000 chunks. Uploads are scanned by the local ClamAV daemon before parsing or indexing. A missing or unhealthy scanner fails closed. PDF parsing runs in a separate child process with CPU, address-space, file-size, descriptor, and wall-clock limits. This is process-level containment, not a complete OS/container sandbox; network isolation, a dedicated parser container, per-workspace quotas, and live scanner integration remain deployment hardening work. Scanned PDFs and encrypted PDFs are rejected. OCR and formal security certification remain outstanding. Keycloak `start-dev` is for local development only; configure TLS, hardened Keycloak mode, secrets, backups, and network policy before production use. Continue to use synthetic data until security review is complete.

## Web interface

The first web interface is in `apps/web`. It provides sign-in, PDF upload,
document search, and grounded answers with sources. The Next.js server runs
the Keycloak OIDC authorization-code flow with PKCE and stores tokens in
httpOnly cookies. When the access token expires, `proxy.ts` uses the refresh
token to get a new access token before the request reaches the page or API
proxy route, so users stay signed in until the Keycloak session ends. Browser
requests go to Next.js route handlers, which add the bearer token and proxy to
the FastAPI service. The browser never sees the token, and the API needs no
CORS change.

Start the API, Keycloak, and Ollama as described above, then run the web app:

```bash
cd apps/web
cp .env.example .env.local
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000). The default settings use
`AIRGAP_API_URL=http://localhost:8000`, `OIDC_ISSUER=http://localhost:8080/realms/airgap`,
and `OIDC_CLIENT_ID=airgap-api`. The `airgap-api` client in the local Keycloak
realm already allows `http://localhost:*` redirect URIs. The web app checks
`/ready` and shows whether the API and models are ready.

Run the web tests and build check:

```bash
cd apps/web
npm test
npm run typecheck
npm run build
```

## Development

```bash
cd apps/api
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
ruff check .
ruff format --check .
mypy app
```

## Offline verification status

The Ollama integration is designed for local runtime use, but offline operation has **not** been verified. A valid offline acceptance test must:

1. Pull and stage all required model and container artifacts while connected.
2. Record image digests, model identifiers, and checksums.
3. Block outbound network and DNS at the host/network boundary.
4. Restart the stack and complete chat and embedding requests.
5. Capture firewall, DNS, and packet evidence showing no external runtime dependency.

A local model, private Compose network, or successful request by itself is not proof of an air gap.

## Security and responsible use

- Never commit secrets, credentials, customer records, patient data, or production documents.
- Use synthetic fixtures for development and demonstrations.
- Treat retrieved documents as untrusted input; defend against prompt injection and malicious files.
- Enforce tenant, user, and document permissions in the API and retrieval layer.
- Do not present generated output as medical advice or automated credit/compliance decisions.
- Review [Security](docs/security/SECURITY.md) before deploying beyond a local development machine.

Report suspected vulnerabilities privately to the repository owner rather than opening a public issue with exploit details.

## Project status

**Stage:** M3.3 secure ingestion has passed CI on its stacked draft PR. M4 now includes deterministic synthetic finance and healthcare administrative PDF corpora plus an access-control demonstration guide. End-to-end role-restricted retrieval and source-citation demonstrations still require deployment-host verification. The M2–M4 work remains on stacked feature branches and is not yet merged into main. Do not treat this milestone as production security certification.

## License

No open-source license has been selected yet. Until a license is added, standard copyright applies and reuse is not automatically permitted.
