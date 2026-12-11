import asyncio

from fastapi import APIRouter, Depends, HTTPException

from app.config import settings
from app.dependencies import get_inference_provider
from app.documents.repository import check_database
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
    """Check runtime reachability and all configured inference models."""
    """Check configured inference models and PostgreSQL readiness."""
    if not await provider.is_available():
        raise HTTPException(
            status_code=503, detail="Local inference runtime unavailable"
        )

    required_models = {
        "chat_model": settings.ollama_chat_model,
        "embedding_model": settings.ollama_embedding_model,
    }
    missing_configuration = [
        name for name, model in required_models.items() if not model
    ]
    if missing_configuration:
        raise HTTPException(
            status_code=503,
            detail=(
                "Inference models are not configured: "
                + ", ".join(missing_configuration)
            ),
        )

    models = await provider.list_models()
    unavailable_models = [
        model for model in required_models.values() if model not in models
    ]
    if unavailable_models:
        raise HTTPException(
            status_code=503,
            detail="Configured inference model(s) are not installed: "
            + ", ".join(unavailable_models),
        )

    if settings.database_url:
        try:
            database_ready = await asyncio.to_thread(check_database)
        except Exception as exc:
            raise HTTPException(
                status_code=503, detail="PostgreSQL is unavailable"
            ) from exc
        if not database_ready:
            raise HTTPException(
                status_code=503, detail="PostgreSQL pgvector extension is unavailable"
            )

    return {
        "status": "ready",
        "provider": settings.inference_provider,
        **required_models,
    }
