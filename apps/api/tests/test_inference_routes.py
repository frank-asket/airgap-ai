from fastapi.testclient import TestClient

from app.dependencies import get_inference_provider
from app.main import app
from app.routes.inference import MAX_EMBEDDING_INPUTS
from app.security.auth import AuthenticatedUser, get_current_user


class FakeProvider:
    async def is_available(self) -> bool:
        return True

    async def list_models(self) -> list[str]:
        return ["test-chat", "test-embed"]

    async def chat(self, prompt: str, system: str | None = None) -> str:
        return f"Echo: {prompt}"

    async def embed(self, inputs: list[str]) -> list[list[float]]:
        return [[0.1, 0.2] for _ in inputs]


def _user_override(roles: frozenset[str] = frozenset({"document_reader"})):
    def override() -> AuthenticatedUser:
        return AuthenticatedUser(
            subject="test-user",
            workspace_id="test-workspace",
            roles=roles,
        )

    return override


def _set_overrides(
    roles: frozenset[str] = frozenset({"document_reader"}),
) -> None:
    app.dependency_overrides[get_inference_provider] = FakeProvider
    app.dependency_overrides[get_current_user] = _user_override(roles)


def test_chat_route_uses_injected_local_provider() -> None:
    _set_overrides()
    try:
        response = TestClient(app).post("/v1/chat", json={"prompt": "hello"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["response"] == "Echo: hello"


def test_embeddings_route_returns_vectors() -> None:
    _set_overrides()
    try:
        response = TestClient(app).post(
            "/v1/embeddings", json={"input": ["alpha", "beta"]}
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["embeddings"] == [[0.1, 0.2], [0.1, 0.2]]


def test_inference_routes_require_document_role() -> None:
    _set_overrides(roles=frozenset({"guest"}))
    try:
        with TestClient(app) as client:
            chat = client.post("/v1/chat", json={"prompt": "hello"})
            embeddings = client.post("/v1/embeddings", json={"input": "alpha"})
    finally:
        app.dependency_overrides.clear()

    assert chat.status_code == 403
    assert embeddings.status_code == 403


def test_embedding_rejects_too_many_inputs() -> None:
    _set_overrides()
    try:
        response = TestClient(app).post(
            "/v1/embeddings",
            json={"input": ["text"] * (MAX_EMBEDDING_INPUTS + 1)},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422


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
    _set_overrides()
    try:
        response = TestClient(app).post(
            "/v1/embeddings", json={"input": ["valid", "  "]}
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
