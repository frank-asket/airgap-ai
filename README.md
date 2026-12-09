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
- **Inference:** Ollama-compatible local runtime
- **Storage:** PostgreSQL + pgvector (planned)
- **Document processing:** local parsing and indexing pipeline (planned)
- **Development:** Docker Compose
- **Identity:** local identity provider / OIDC integration (planned)

See [Architecture](docs/architecture/overview.md), [Roadmap](docs/ROADMAP.md), and [Security](docs/security/SECURITY.md).

## Repository layout

```text
apps/
  api/                 FastAPI application and inference adapter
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
   docker compose --profile inference up --build -d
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
     -H 'Content-Type: application/json' \
     -d '{"prompt":"Reply with the words AirGap AI is running."}'
   ```

5. Generate embeddings (requires `OLLAMA_EMBEDDING_MODEL`):

   ```bash
   curl -X POST http://localhost:8000/v1/embeddings \
     -H 'Content-Type: application/json' \
     -d '{"input":"A synthetic internal policy document."}'
   ```

Ollama is not published on a host port. The API calls it over the private Compose network. Do not expose the Ollama API directly to untrusted networks.

### Model selection and licensing

No model is selected or downloaded by default. Choose a model only after checking the host's available RAM, disk, expected context length, hardware acceleration, and the model's current license and usage restrictions. Record the exact model tag and digest for reproducible deployments. Model tags and licenses can change; verify them at selection time.

## API behavior

- `GET /health`: process liveness; no dependency checks.
- `GET /ready`: checks Ollama reachability and verifies that both the configured chat and embedding models are present.
- `POST /v1/chat`: non-streaming chat completion through the configured local provider.
- `POST /v1/embeddings`: local embeddings through the configured embedding model.

If no model is configured or available, readiness returns HTTP 503. Inference requests return a clear service-unavailable response rather than silently falling back to a cloud provider.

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

**Stage:** M1 local inference integration in progress. The integration is implemented behind an opt-in Compose profile; model selection, runtime execution, hardware benchmarks, and offline verification remain operator validation tasks.

## License

No open-source license has been selected yet. Until a license is added, standard copyright applies and reuse is not automatically permitted.
