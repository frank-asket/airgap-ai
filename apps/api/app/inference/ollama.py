from typing import Any

import httpx

from app.config import Settings, settings
from app.inference.base import InferenceProvider


class OllamaProvider(InferenceProvider):
    def __init__(
        self,
        config: Settings = settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.config = config
        self.client = client or httpx.AsyncClient(
            base_url=config.ollama_base_url,
            timeout=config.ollama_timeout_seconds,
            trust_env=False,
        )
        self._owns_client = client is None

    async def close(self) -> None:
        if self._owns_client:
            await self.client.aclose()

    async def is_available(self) -> bool:
        try:
            response = await self.client.get("/api/tags")
            return response.is_success
        except httpx.HTTPError:
            return False

    async def list_models(self) -> list[str]:
        response = await self.client.get("/api/tags")
        response.raise_for_status()
        payload = response.json()
        return [
            str(model.get("name", ""))
            for model in payload.get("models", [])
            if model.get("name")
        ]

    async def chat(self, prompt: str, system: str | None = None) -> str:
        if not self.config.ollama_chat_model:
            raise ValueError("OLLAMA_CHAT_MODEL is not configured")

        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        response = await self.client.post(
            "/api/chat",
            json={
                "model": self.config.ollama_chat_model,
                "messages": messages,
                "stream": False,
            },
        )
        response.raise_for_status()
        return str(response.json()["message"]["content"])

    async def embed(self, inputs: list[str]) -> list[list[float]]:
        if not self.config.ollama_embedding_model:
            raise ValueError("OLLAMA_EMBEDDING_MODEL is not configured")
        if not inputs:
            return []

        response = await self.client.post(
            "/api/embed",
            json={
                "model": self.config.ollama_embedding_model,
                "input": inputs,
            },
        )
        response.raise_for_status()
        payload: dict[str, Any] = response.json()
        embeddings = payload.get("embeddings")
        if not isinstance(embeddings, list):
            raise ValueError("Ollama returned an invalid embeddings response")
        if len(embeddings) != len(inputs):
            raise ValueError("Embedding count did not match input count")
        return [[float(value) for value in vector] for vector in embeddings]
