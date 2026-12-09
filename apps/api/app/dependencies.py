from collections.abc import AsyncIterator

from app.config import settings
from app.inference.base import InferenceProvider
from app.inference.ollama import OllamaProvider


async def get_inference_provider() -> AsyncIterator[InferenceProvider]:
    if settings.inference_provider != "ollama":
        raise RuntimeError(
            f"Unsupported inference provider: {settings.inference_provider}"
        )
    provider = OllamaProvider()
    try:
        yield provider
    finally:
        await provider.close()
