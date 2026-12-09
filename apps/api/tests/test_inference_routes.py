from fastapi.testclient import TestClient

from app.dependencies import get_inference_provider
from app.main import app


class FakeProvider:
    async def is_available(self) -> bool:
        return True

    async def list_models(self) -> list[str]:
        return ["test-chat"]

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


def test_readiness_requires_configured_chat_model() -> None:
    from app.config import settings

    original_model = settings.ollama_chat_model
    object.__setattr__(settings, "ollama_chat_model", "test-chat")
    app.dependency_overrides[get_inference_provider] = FakeProvider
    try:
        response = TestClient(app).get("/ready")
    finally:
        app.dependency_overrides.clear()
        object.__setattr__(settings, "ollama_chat_model", original_model)

    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_embedding_rejects_blank_input() -> None:
    app.dependency_overrides[get_inference_provider] = FakeProvider
    try:
        response = TestClient(app).post(
            "/v1/embeddings", json={"input": ["valid", "  "]}
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
