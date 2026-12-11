# Local inference runtime

## Runtime boundary

The API depends on the `InferenceProvider` interface. The current implementation is
`OllamaProvider`, which calls only the configured Ollama base URL. There is no hosted
provider fallback.

The adapter uses Ollama's non-streaming `POST /api/chat` endpoint for chat and
`POST /api/embed` for embeddings. Keep the Ollama service on the private Compose
network; the Compose configuration does not publish port 11434 to the host.

## Configuration

- `INFERENCE_PROVIDER`: provider implementation; currently `ollama` only.
- `OLLAMA_BASE_URL`: local Ollama API URL.
- `OLLAMA_CHAT_MODEL`: exact locally installed chat model name/tag.
- `OLLAMA_EMBEDDING_MODEL`: exact locally installed embedding model name/tag.
- `OLLAMA_TIMEOUT_SECONDS`: request timeout.

Model downloads are explicit operator actions. Do not add automatic model pulls to
application startup: that would make startup network-dependent and unpredictable.

## Readiness semantics

- `/health` indicates only that the API process responds.
- `/ready` requires the Ollama API to respond and both configured chat and embedding
  models to appear in its local model list.
- A ready response therefore confirms that both inference capabilities have their
  configured model artifacts available, but it does not prove successful inference.

## Offline deployment

This integration has not yet passed an offline network-isolation test. Before claiming
air-gapped operation, stage all artifacts, block outbound traffic and DNS outside the
container network, restart the stack, exercise chat and embeddings, and capture
network-level evidence. See the root README for the acceptance procedure.
