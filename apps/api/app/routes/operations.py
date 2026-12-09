from fastapi import APIRouter, Depends, HTTPException

from app.config import settings
from app.dependencies import get_inference_provider
from app.inference.base import InferenceProvider

router = APIRouter(tags=["operations"])


@router.get("/health")
async def health() -> dict[str, str]:
    """Basic process health; does not imply model or database readiness."""
    return {"status": "ok", "service": "airgap-ai-api"}


@router.get("/ready")
async def readiness(
    provider: InferenceProvider = Depends(get_inference_provider),  # noqa: B008
) -> dict[str, object]:
    """Check local runtime reachability and configured chat model availability."""
    if not await provider.is_available():
        raise HTTPException(
            status_code=503, detail="Local inference runtime unavailable"
        )

    if not settings.ollama_chat_model:
        raise HTTPException(
            status_code=503, detail="OLLAMA_CHAT_MODEL is not configured"
        )

    models = await provider.list_models()
    if settings.ollama_chat_model not in models:
        raise HTTPException(
            status_code=503,
            detail=(
                "Configured chat model is not available: "
                f"{settings.ollama_chat_model}"
            ),
        )
    return {
        "status": "ready",
        "provider": settings.inference_provider,
        "chat_model": settings.ollama_chat_model,
    }
