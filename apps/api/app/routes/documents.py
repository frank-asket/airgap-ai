import asyncio
import hashlib
import hmac
import re
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query, UploadFile
from pydantic import BaseModel

from app.config import settings
from app.dependencies import get_inference_provider
from app.documents import repository, storage
from app.documents.chunking import chunk_text
from app.documents.pdf import DocumentValidationError, extract_pdf_text
from app.inference.base import InferenceProvider

router = APIRouter(prefix="/v1/documents", tags=["documents"])
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_EXTRACTED_CHARS = 1_000_000
MAX_DOCUMENT_CHUNKS = 1_000
WORKSPACE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


class DocumentCreated(BaseModel):
    id: UUID
    title: str
    filename: str
    chunks: int
    sha256: str


class SearchResult(BaseModel):
    results: list[dict[str, object]]


class DocumentReindexed(BaseModel):
    id: UUID
    chunks: int
    embedding_model: str


def require_document_key(
    x_api_key: str | None = Header(default=None),  # noqa: B008
) -> None:
    expected = settings.document_api_key
    if not expected:
        raise HTTPException(status_code=503, detail="Document API is disabled")
    if x_api_key is None or not hmac.compare_digest(x_api_key, expected):
        raise HTTPException(status_code=401, detail="Invalid API key")


def validate_workspace_id(value: str) -> str:
    if not WORKSPACE_PATTERN.fullmatch(value):
        raise HTTPException(status_code=422, detail="Invalid workspace identifier")
    return value


@router.post("", response_model=DocumentCreated, status_code=201)
async def upload_document(
    file: UploadFile,
    title: str = Query(default="", max_length=200),
    workspace_id: str = Header(alias="X-Workspace-ID"),  # noqa: B008
    _: None = Depends(require_document_key),  # noqa: B008
    provider: InferenceProvider = Depends(get_inference_provider),  # noqa: B008
) -> DocumentCreated:
    workspace_id = validate_workspace_id(workspace_id)
    filename = Path(file.filename or "document.pdf").name[:255]
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=415, detail="Only PDF uploads are supported")
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    await file.close()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="PDF exceeds the 10 MiB limit")
    try:
        extracted = await asyncio.to_thread(extract_pdf_text, data)
    except DocumentValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if len(extracted) > MAX_EXTRACTED_CHARS:
        raise HTTPException(
            status_code=413, detail="Extracted PDF text exceeds the 1 MB limit"
        )
    chunks = chunk_text(extracted)
    if not chunks:
        raise HTTPException(status_code=422, detail="PDF contains no indexable text")
    if len(chunks) > MAX_DOCUMENT_CHUNKS:
        raise HTTPException(status_code=413, detail="PDF produces too many text chunks")
    try:
        embeddings = await provider.embed(chunks)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Local embedding failed") from exc
    if len(embeddings) != len(chunks):
        raise HTTPException(
            status_code=502, detail="Embedding count did not match chunks"
        )

    document_id = uuid4()
    safe_title = title.strip() or filename
    digest = hashlib.sha256(data).hexdigest()
    storage_key = f"{document_id}.pdf"
    stored = False
    try:
        storage.save_document(document_id, data)
        stored = True
        await asyncio.to_thread(
            repository.insert_document,
            document_id=document_id,
            workspace_id=workspace_id,
            title=safe_title,
            original_filename=filename,
            content_sha256=digest,
            storage_key=storage_key,
            embedding_model=settings.ollama_embedding_model,
            chunks=chunks,
            embeddings=embeddings,
        )
    except Exception as exc:
        if stored:
            storage.delete_document(storage_key)
        raise HTTPException(
            status_code=503, detail="Document could not be indexed"
        ) from exc
    return DocumentCreated(
        id=document_id,
        title=safe_title,
        filename=filename,
        chunks=len(chunks),
        sha256=digest,
    )


@router.get("/search", response_model=SearchResult)
async def search_documents(
    q: str = Query(min_length=1, max_length=4_000),
    workspace_id: str = Header(alias="X-Workspace-ID"),
    limit: int = Query(default=5, ge=1, le=20),
    _: None = Depends(require_document_key),  # noqa: B008
    provider: InferenceProvider = Depends(get_inference_provider),  # noqa: B008
) -> SearchResult:
    workspace_id = validate_workspace_id(workspace_id)
    try:
        vectors = await provider.embed([q])
        if len(vectors) != 1 or not vectors[0]:
            raise ValueError("Invalid query embedding")
        results = await asyncio.to_thread(
            repository.search_chunks,
            workspace_id=workspace_id,
            embedding_model=settings.ollama_embedding_model,
            embedding=vectors[0],
            limit=limit,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail="Document search unavailable"
        ) from exc
    return SearchResult(results=results)


@router.post("/{document_id}/reindex", response_model=DocumentReindexed)
async def reindex_document(
    document_id: UUID,
    workspace_id: str = Header(alias="X-Workspace-ID"),  # noqa: B008
    _: None = Depends(require_document_key),  # noqa: B008
    provider: InferenceProvider = Depends(get_inference_provider),  # noqa: B008
) -> DocumentReindexed:
    workspace_id = validate_workspace_id(workspace_id)
    try:
        data = await asyncio.to_thread(storage.read_document, document_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Document file not found") from exc

    try:
        extracted = await asyncio.to_thread(extract_pdf_text, data)
    except DocumentValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if len(extracted) > MAX_EXTRACTED_CHARS:
        raise HTTPException(
            status_code=413, detail="Extracted PDF text exceeds the 1 MB limit"
        )
    chunks = chunk_text(extracted)
    if not chunks or len(chunks) > MAX_DOCUMENT_CHUNKS:
        raise HTTPException(status_code=422, detail="Document cannot be re-indexed")

    try:
        embeddings = await provider.embed(chunks)
        if len(embeddings) != len(chunks):
            raise ValueError("Embedding count did not match chunks")
        updated = await asyncio.to_thread(
            repository.reindex_document,
            document_id=document_id,
            workspace_id=workspace_id,
            embedding_model=settings.ollama_embedding_model,
            chunks=chunks,
            embeddings=embeddings,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail="Document re-indexing failed"
        ) from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Document not found")
    return DocumentReindexed(
        id=document_id,
        chunks=len(chunks),
        embedding_model=settings.ollama_embedding_model,
    )


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    document_id: UUID,
    workspace_id: str = Header(alias="X-Workspace-ID"),
    _: None = Depends(require_document_key),  # noqa: B008
) -> None:
    workspace_id = validate_workspace_id(workspace_id)
    storage_key = await asyncio.to_thread(
        repository.remove_document,
        workspace_id=workspace_id,
        document_id=document_id,
    )
    if storage_key is None:
        raise HTTPException(status_code=404, detail="Document not found")
    await asyncio.to_thread(storage.delete_document, storage_key)
