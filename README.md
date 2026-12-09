# AirGap AI

**Private enterprise AI. Deployed on your infrastructure.**

AirGap AI is a local-first, on-premise AI platform for organizations that need document intelligence and AI-assisted workflows while retaining control over their data and runtime environment.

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

- **Web:** Next.js + TypeScript (planned)
- **API:** FastAPI + Python
- **Inference:** Ollama-compatible local runtime (planned)
- **Storage:** PostgreSQL + pgvector (planned)
- **Document processing:** local parsing and indexing pipeline
- **Development:** Docker Compose
- **Identity:** local identity provider / OIDC integration (planned)

See [Architecture](docs/architecture/overview.md), [Roadmap](docs/ROADMAP.md), and [Security](docs/security/SECURITY.md).

## Repository layout

```text
apps/
  api/                 FastAPI application
  web/                 Web interface (planned)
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

## Quick start

Requirements: Docker Engine and Docker Compose plugin.

1. Clone the repository.
2. Copy the environment template:

   ```bash
   cp .env.example .env
   ```

3. Start the API:

   ```bash
   docker compose up --build
   ```

4. Check the health endpoint:

   ```bash
   curl http://localhost:8000/health
   ```

The initial scaffold exposes a health endpoint only. Model serving, document ingestion, authentication, authorization, and RAG are not implemented yet.

## Development

Run API tests locally:

```bash
cd apps/api
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-dev.txt
pytest
```

## Security and responsible use

- Never commit secrets, credentials, customer records, patient data, or production documents.
- Use synthetic fixtures for development and demonstrations.
- Treat retrieved documents as untrusted input; defend against prompt injection and malicious files.
- Enforce tenant, user, and document permissions in the API and retrieval layer.
- Do not present generated output as medical advice or automated credit/compliance decisions.
- Review [Security](docs/security/SECURITY.md) before deploying beyond a local development machine.

Report suspected vulnerabilities privately to the repository owner rather than opening a public issue with exploit details.

## Project status

**Stage:** Foundation scaffold.

The repository does not yet provide a production-ready AI assistant or verified air-gapped deployment. See the [roadmap](docs/ROADMAP.md) for implementation milestones and acceptance criteria.

## License

No open-source license has been selected yet. Until a license is added, standard copyright applies and reuse is not automatically permitted.
