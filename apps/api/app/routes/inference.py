from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from app.config import settings
from app.dependencies import get_inference_provider
from app.inference.base import InferenceProvider
from app.security.auth import AuthenticatedUser, get_current_user
from app.security.authorization import require_role

router = APIRouter(prefix="/v1", tags=["inference"])
MAX_EMBEDDING_INPUTS = 64


class ChatRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=32_000)
    system: str | None = Field(default=None, max_length=8_000)


class ChatResponse(BaseModel):
    response: str
    model: str


class EmbeddingRequest(BaseModel):
    input: str | list[str]

    @field_validator("input")
    @classmethod
    def validate_input(cls, value: str | list[str]) -> str | list[str]:
        values = [value] if isinstance(value, str) else value
        if not values or any(not text.strip() for text in values):
            raise ValueError("input must contain non-empty text")
        if len(values) > MAX_EMBEDDING_INPUTS:
            raise ValueError(f"input must contain at most {MAX_EMBEDDING_INPUTS} texts")
        if any(len(text) > 32_000 for text in values):
            raise ValueError("each input must be at most 32000 characters")
        return value

    def texts(self) -> list[str]:
        return [self.input] if isinstance(self.input, str) else self.input


class EmbeddingResponse(BaseModel):
    embeddings: list[list[float]]
    model: str


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    user: AuthenticatedUser = Depends(get_current_user),  # noqa: B008
    provider: InferenceProvider = Depends(get_inference_provider),  # noqa: B008
) -> ChatResponse:
    require_role(user, "document_reader", "document_writer", "document_admin")
    try:
        result = await provider.chat(request.prompt, request.system)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail="Local inference request failed"
        ) from exc
    return ChatResponse(response=result, model=settings.ollama_chat_model)


@router.post("/embeddings", response_model=EmbeddingResponse)
async def embeddings(
    request: EmbeddingRequest,
    user: AuthenticatedUser = Depends(get_current_user),  # noqa: B008
    provider: InferenceProvider = Depends(get_inference_provider),  # noqa: B008
) -> EmbeddingResponse:
    require_role(user, "document_reader", "document_writer", "document_admin")
    try:
        vectors = await provider.embed(request.texts())
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail="Local embedding request failed"
        ) from exc
    return EmbeddingResponse(
        embeddings=vectors,
        model=settings.ollama_embedding_model,
    )
