from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.dependencies import get_inference_provider
from app.inference.base import InferenceProvider
from app.main import app
from app.routes import operations


class FakeInferenceProvider(InferenceProvider):
    def __init__(
        self,
        *,
        available: bool = True,
        models: list[str] | None = None,
    ) -> None:
        self.available = available
        self.models = models or []

    async def is_available(self) -> bool:
        return self.available

    async def list_models(self) -> list[str]:
        if not self.available:
            raise RuntimeError("offline")
        return self.models

    async def chat(self, prompt: str, system: str | None = None) -> str:
        return "response"

    async def embed(self, inputs: list[str]) -> list[list[float]]:
        return [[0.1] for _ in inputs]


@pytest.fixture
def client() -> Iterator[TestClient]:
    yield TestClient(app)
    app.dependency_overrides.clear()


def configure(
    monkeypatch: pytest.MonkeyPatch,
    *,
    chat_model: str = "local-chat",
    embedding_model: str = "local-embed",
) -> None:
    monkeypatch.setattr(
        operations,
        "settings",
        Settings(
            inference_provider="ollama",
            ollama_chat_model=chat_model,
            ollama_embedding_model=embedding_model,
        ),
    )


def test_readiness_returns_503_when_runtime_is_unavailable(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    configure(monkeypatch)
    app.dependency_overrides[get_inference_provider] = lambda: FakeInferenceProvider(
        available=False
    )

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == "Local inference runtime unavailable"


@pytest.mark.parametrize(
    ("chat_model", "embedding_model", "missing"),
    [
        ("", "local-embed", "chat_model"),
        ("local-chat", "", "embedding_model"),
    ],
)
def test_readiness_requires_both_model_settings(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    chat_model: str,
    embedding_model: str,
    missing: str,
) -> None:
    configure(
        monkeypatch,
        chat_model=chat_model,
        embedding_model=embedding_model,
    )
    app.dependency_overrides[get_inference_provider] = lambda: FakeInferenceProvider(
        models=["local-chat", "local-embed"]
    )

    response = client.get("/ready")

    assert response.status_code == 503
    assert missing in response.json()["detail"]


@pytest.mark.parametrize(
    ("models", "missing"),
    [
        (["local-embed"], "local-chat"),
        (["local-chat"], "local-embed"),
    ],
)
def test_readiness_requires_both_models_to_be_installed(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    models: list[str],
    missing: str,
) -> None:
    configure(monkeypatch)
    app.dependency_overrides[get_inference_provider] = lambda: FakeInferenceProvider(
        models=models
    )

    response = client.get("/ready")

    assert response.status_code == 503
    assert missing in response.json()["detail"]


def test_readiness_succeeds_when_runtime_and_both_models_are_available(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    configure(monkeypatch)
    app.dependency_overrides[get_inference_provider] = lambda: FakeInferenceProvider(
        models=["local-chat", "local-embed"]
    )

    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "provider": "ollama",
        "chat_model": "local-chat",
        "embedding_model": "local-embed",
    }
