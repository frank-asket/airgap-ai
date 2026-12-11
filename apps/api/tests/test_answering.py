from collections.abc import AsyncIterator

from fastapi.testclient import TestClient

from app.dependencies import get_inference_provider
from app.documents import repository
from app.main import app
from app.security.auth import AuthenticatedUser, get_current_user


class StubProvider:
    def __init__(self, answer: str = "Submit within 30 days [S1].") -> None:
        self.answer = answer
        self.chat_calls = 0

    async def embed(self, inputs: list[str]) -> list[list[float]]:
        return [[0.1, 0.2]]

    async def chat(self, prompt: str, system: str | None = None) -> str:
        self.chat_calls += 1
        assert "untrusted quoted data" in (system or "")
        return self.answer


def _provider_override(provider: StubProvider):
    async def override() -> AsyncIterator[StubProvider]:
        yield provider

    return override


def _user_override() -> AuthenticatedUser:
    return AuthenticatedUser(
        subject="finance-reader",
        workspace_id="finance-demo",
        roles=frozenset({"document_reader"}),
    )


def test_grounded_answer_returns_only_cited_authorized_sources(
    monkeypatch,
) -> None:
    provider = StubProvider()
    monkeypatch.setattr(
        repository,
        "search_chunks",
        lambda **kwargs: [
            {
                "document_id": "11111111-1111-4111-8111-111111111111",
                "title": "Synthetic Expense Policy",
                "filename": "expense_policy.pdf",
                "chunk_index": 0,
                "snippet": "Submit claims within 30 calendar days.",
                "similarity": 0.82,
            },
            {
                "document_id": "22222222-2222-4222-8222-222222222222",
                "title": "Uncited Source",
                "filename": "other.pdf",
                "chunk_index": 1,
                "snippet": "Unrelated policy text.",
                "similarity": 0.79,
            },
        ],
    )
    monkeypatch.setattr(repository, "append_audit_event", lambda **kwargs: None)
    app.dependency_overrides[get_current_user] = _user_override
    app.dependency_overrides[get_inference_provider] = _provider_override(provider)
    try:
        with TestClient(app) as client:
            response = client.post(
                "/v1/documents/answer",
                json={"question": "When must an expense claim be submitted?"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["answer"] == "Submit within 30 days [S1]."
    assert [source["filename"] for source in payload["sources"]] == [
        "expense_policy.pdf"
    ]
    assert provider.chat_calls == 1


def test_answer_abstains_when_retrieval_is_weak(monkeypatch) -> None:
    provider = StubProvider()
    monkeypatch.setattr(
        repository,
        "search_chunks",
        lambda **kwargs: [
            {
                "document_id": "11111111-1111-4111-8111-111111111111",
                "title": "Low relevance",
                "filename": "low.pdf",
                "chunk_index": 0,
                "snippet": "Unrelated content.",
                "similarity": 0.12,
            }
        ],
    )
    monkeypatch.setattr(repository, "append_audit_event", lambda **kwargs: None)
    app.dependency_overrides[get_current_user] = _user_override
    app.dependency_overrides[get_inference_provider] = _provider_override(provider)
    try:
        with TestClient(app) as client:
            response = client.post(
                "/v1/documents/answer",
                json={"question": "What is the expense submission deadline?"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["sources"] == []
    assert "not have enough information" in response.json()["answer"]
    assert provider.chat_calls == 0


def test_answer_abstains_when_model_omits_or_invents_citations(monkeypatch) -> None:
    provider = StubProvider("The deadline is 30 days [S9].")
    monkeypatch.setattr(
        repository,
        "search_chunks",
        lambda **kwargs: [
            {
                "document_id": "11111111-1111-4111-8111-111111111111",
                "title": "Synthetic Expense Policy",
                "filename": "expense_policy.pdf",
                "chunk_index": 0,
                "snippet": "Submit claims within 30 calendar days.",
                "similarity": 0.82,
            }
        ],
    )
    monkeypatch.setattr(repository, "append_audit_event", lambda **kwargs: None)
    app.dependency_overrides[get_current_user] = _user_override
    app.dependency_overrides[get_inference_provider] = _provider_override(provider)
    try:
        with TestClient(app) as client:
            response = client.post(
                "/v1/documents/answer",
                json={"question": "When must an expense claim be submitted?"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["sources"] == []
    assert "source-supported" in response.json()["answer"]


def test_answer_rejects_malformed_question_before_inference() -> None:
    provider = StubProvider()
    app.dependency_overrides[get_current_user] = _user_override
    app.dependency_overrides[get_inference_provider] = _provider_override(provider)
    try:
        with TestClient(app) as client:
            response = client.post("/v1/documents/answer", json={"question": ""})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
    assert provider.chat_calls == 0


def test_answer_requires_reader_or_writer_role() -> None:
    provider = StubProvider()

    def unauthorized_user() -> AuthenticatedUser:
        return AuthenticatedUser(
            subject="finance-guest",
            workspace_id="finance-demo",
            roles=frozenset({"guest"}),
        )

    app.dependency_overrides[get_current_user] = unauthorized_user
    app.dependency_overrides[get_inference_provider] = _provider_override(provider)
    try:
        with TestClient(app) as client:
            response = client.post(
                "/v1/documents/answer",
                json={"question": "What is the expense deadline?"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403
    assert provider.chat_calls == 0


def test_answer_returns_gateway_error_when_local_chat_fails(monkeypatch) -> None:
    class FailingProvider(StubProvider):
        async def chat(self, prompt: str, system: str | None = None) -> str:
            raise RuntimeError("local model unavailable")

    provider = FailingProvider()
    monkeypatch.setattr(
        repository,
        "search_chunks",
        lambda **kwargs: [
            {
                "document_id": "11111111-1111-4111-8111-111111111111",
                "title": "Synthetic Expense Policy",
                "filename": "expense_policy.pdf",
                "chunk_index": 0,
                "snippet": "Submit claims within 30 calendar days.",
                "similarity": 0.82,
            }
        ],
    )
    app.dependency_overrides[get_current_user] = _user_override
    app.dependency_overrides[get_inference_provider] = _provider_override(provider)
    try:
        with TestClient(app) as client:
            response = client.post(
                "/v1/documents/answer",
                json={"question": "When must an expense claim be submitted?"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 502
