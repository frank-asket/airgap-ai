from abc import ABC, abstractmethod
from typing import Any


class InferenceProvider(ABC):
    @abstractmethod
    async def is_available(self) -> bool:
        """Return whether the inference runtime can be reached."""

    @abstractmethod
    async def list_models(self) -> list[str]:
        """Return locally available model names."""

    @abstractmethod
    async def chat(self, prompt: str, system: str | None = None) -> str:
        """Generate a response from a local chat model."""

    @abstractmethod
    async def embed(self, inputs: list[str]) -> list[list[float]]:
        """Create local embeddings for one or more texts."""
