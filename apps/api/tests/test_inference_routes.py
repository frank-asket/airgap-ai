from fastapi.testclient import TestClient

from app.dependencies import get_inference_provider
from app.main import app


class FakeProvider:
    async def is_available(self) -> bool:
        return True

    async def list_models(self) -> list[str]:
        return ["test-chat", "test-embed"]

    async def chat(self, prompt: str, system: str | None = None) -> str:
        return f"Echo: {prompt}"

    async def embed(self, inputs: list[str]) -> list[list[float]]:
        return [[0.1, 0.2] for _ in inputs]


def test_chat_route_uses_injected_local_provider() -> None:
    app.dependency_overrides[get_inference_provider] = FakeProvider
    try:
        response = TestClient(app).post(
            "/v1/chat", json={"prompt": "hello"}
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["response"] == "Echo: hello"


def test_embeddings_route_returns_vectors() -> None:
    app.dependency_overrides[get_inference_provider] = FakeProvider
    try:
        response = TestClient(app).post(
            "/v1/embeddings", json={"input": ["alpha", "beta"]}
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["embeddings"] == [[0.1, 0.2], [0.1, 0.2]]


def test_readiness_requires_chat_and_embedding_models() -> None:
    from app.config import settings

    original_chat = settings.ollama_chat_model
    original_embedding = settings.ollama_embedding_model
    object.__setattr__(settings, "ollama_chat_model", "test-chat")
    object.__setattr__(settings, "ollama_embedding_model", "test-embed")
    app.dependency_overrides[get_inference_provider] = FakeProvider
    try:
        response = TestClient(app).get("/ready")
    finally:
        app.dependency_overrides.clear()
        object.__setattr__(settings, "ollama_chat_model", original_chat)
        object.__setattr__(settings, "ollama_embedding_model", original_embedding)

    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert response.json()["chat_model"] == "test-chat"
    assert response.json()["embedding_model"] == "test-embed"


def test_readiness_fails_when_embedding_model_is_not_installed() -> None:
    from app.config import settings

    original_chat = settings.ollama_chat_model
    original_embedding = settings.ollama_embedding_model
    object.__setattr__(settings, "ollama_chat_model", "test-chat")
    object.__setattr__(settings, "ollama_embedding_model", "missing-embed")
    app.dependency_overrides[get_inference_provider] = FakeProvider
    try:
        response = TestClient(app).get("/ready")
    finally:
        app.dependency_overrides.clear()
        object.__setattr__(settings, "ollama_chat_model", original_chat)
        object.__setattr__(settings, "ollama_embedding_model", original_embedding)

    assert response.status_code == 503
    assert "missing-embed" in response.json()["detail"]


def test_embedding_rejects_blank_input() -> None:
    app.dependency_overrides[get_inference_provider] = FakeProvider
    try:
        response = TestClient(app).post(
            "/v1/embeddings", json={"input": ["valid", "  "]}
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
