import json

import httpx
import pytest

from app.config import Settings
from app.inference.ollama import OllamaProvider


@pytest.mark.asyncio
async def test_chat_uses_configured_model_and_non_streaming_request() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={"message": {"role": "assistant", "content": "Local response"}},
        )

    config = Settings(ollama_chat_model="test-chat")
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://ollama"
    ) as client:
        provider = OllamaProvider(config=config, client=client)
        answer = await provider.chat("Hello", "Be concise.")

    assert answer == "Local response"
    assert captured["body"] == {
        "model": "test-chat",
        "messages": [
            {"role": "system", "content": "Be concise."},
            {"role": "user", "content": "Hello"},
        ],
        "stream": False,
    }


@pytest.mark.asyncio
async def test_embeddings_use_local_embed_endpoint() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"embeddings": [[0.1, 0.2], [0.3, 0.4]]})

    config = Settings(ollama_embedding_model="test-embed")
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://ollama"
    ) as client:
        provider = OllamaProvider(config=config, client=client)
        vectors = await provider.embed(["one", "two"])

    assert captured["path"] == "/api/embed"
    assert captured["body"] == {"model": "test-embed", "input": ["one", "two"]}
    assert vectors == [[0.1, 0.2], [0.3, 0.4]]


@pytest.mark.asyncio
async def test_runtime_unavailable_is_reported_without_external_fallback() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://ollama"
    ) as client:
        provider = OllamaProvider(client=client)
        assert await provider.is_available() is False
