import asyncio
import hashlib
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field

from app.config import settings
from app.dependencies import get_inference_provider
from app.documents import repository, storage
from app.documents.chunking import chunk_text
from app.documents.pdf import (
    DocumentParserUnavailable,
    DocumentValidationError,
    extract_pdf_text,
)
from app.documents.scanning import MalwareDetected, ScannerUnavailable, scan_document
from app.inference.base import InferenceProvider
from app.security.auth import AuthenticatedUser, get_current_user
from app.security.authorization import require_document_access

router = APIRouter(prefix="/v1/documents", tags=["documents"])
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_EXTRACTED_CHARS = 1_000_000
MAX_DOCUMENT_CHUNKS = 1_000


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


class ACLGrant(BaseModel):
    subject: str = Field(min_length=1, max_length=255)
    permission: str = Field(pattern="^(read|write)$")


def _require_role(user: AuthenticatedUser, *roles: str) -> None:
    if not user.roles.intersection(roles):
        raise HTTPException(status_code=403, detail="Insufficient role")


async def _audit(
    user: AuthenticatedUser,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    metadata: dict[str, object] | None = None,
) -> None:
    try:
        await asyncio.to_thread(
            repository.append_audit_event,
            workspace_id=user.workspace_id,
            actor_subject=user.subject,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            event_metadata=metadata,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail="Security audit log unavailable"
        ) from exc


@router.post("", response_model=DocumentCreated, status_code=201)
async def upload_document(
    file: UploadFile,
    title: str = Query(default="", max_length=200),
    user: AuthenticatedUser = Depends(get_current_user),  # noqa: B008
    provider: InferenceProvider = Depends(get_inference_provider),  # noqa: B008
) -> DocumentCreated:
    _require_role(user, "document_writer", "document_admin")
    filename = Path(file.filename or "document.pdf").name[:255]
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=415, detail="Only PDF uploads are supported")
    try:
        await asyncio.to_thread(
            repository.check_upload_rate_limit,
            workspace_id=user.workspace_id,
            subject=user.subject,
            limit=settings.uploads_per_minute,
        )
    except repository.UploadRateLimitExceeded as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail="Upload throttling is unavailable"
        ) from exc
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    await file.close()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="PDF exceeds the 10 MiB limit")
    try:
        await asyncio.to_thread(scan_document, data)
    except MalwareDetected as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ScannerUnavailable as exc:
        raise HTTPException(
            status_code=503, detail="Malware scanning is unavailable"
        ) from exc
    try:
        extracted = await asyncio.to_thread(extract_pdf_text, data)
    except DocumentValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except DocumentParserUnavailable as exc:
        raise HTTPException(
            status_code=503, detail="PDF parser is unavailable"
        ) from exc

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
            workspace_id=user.workspace_id,
            owner_subject=user.subject,
            actor_subject=user.subject,
            title=safe_title,
            original_filename=filename,
            content_sha256=digest,
            storage_key=storage_key,
            embedding_model=settings.ollama_embedding_model,
            chunks=chunks,
            embeddings=embeddings,
            byte_size=len(data),
            workspace_quota_bytes=settings.workspace_storage_quota_bytes,
        )
    except repository.WorkspaceQuotaExceeded as exc:
        if stored:
            storage.delete_document(storage_key)
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except repository.WorkspaceQuotaUnverified as exc:
        if stored:
            storage.delete_document(storage_key)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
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
    limit: int = Query(default=5, ge=1, le=20),
    user: AuthenticatedUser = Depends(get_current_user),  # noqa: B008
    provider: InferenceProvider = Depends(get_inference_provider),  # noqa: B008
) -> SearchResult:
    _require_role(user, "document_reader", "document_writer", "document_admin")
    try:
        vectors = await provider.embed([q])
        if len(vectors) != 1 or not vectors[0]:
            raise ValueError("Invalid query embedding")
        results = await asyncio.to_thread(
            repository.search_chunks,
            workspace_id=user.workspace_id,
            subject=user.subject,
            is_admin="document_admin" in user.roles,
            embedding_model=settings.ollama_embedding_model,
            embedding=vectors[0],
            limit=limit,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail="Document search unavailable"
        ) from exc
    await _audit(
        user, "document.search", "workspace", metadata={"result_count": len(results)}
    )
    return SearchResult(results=results)


@router.post("/{document_id}/reindex", response_model=DocumentReindexed)
async def reindex_document(
    document_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),  # noqa: B008
    provider: InferenceProvider = Depends(get_inference_provider),  # noqa: B008
) -> DocumentReindexed:
    _require_role(user, "document_writer", "document_admin")
    require_document_access(user, document_id, "write")
    try:
        data = await asyncio.to_thread(storage.read_document, document_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Document file not found") from exc
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="PDF exceeds the 10 MiB limit")

    try:
        await asyncio.to_thread(scan_document, data)
    except MalwareDetected as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ScannerUnavailable as exc:
        raise HTTPException(
            status_code=503, detail="Malware scanning is unavailable"
        ) from exc
    try:
        extracted = await asyncio.to_thread(extract_pdf_text, data)
    except DocumentValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except DocumentParserUnavailable as exc:
        raise HTTPException(
            status_code=503, detail="PDF parser is unavailable"
        ) from exc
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
            workspace_id=user.workspace_id,
            subject=user.subject,
            actor_subject=user.subject,
            is_admin="document_admin" in user.roles,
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


@router.post("/{document_id}/acl", status_code=204)
async def grant_document_access(
    document_id: UUID,
    grant: ACLGrant,
    user: AuthenticatedUser = Depends(get_current_user),  # noqa: B008
) -> None:
    _require_role(user, "document_writer", "document_admin")
    granted = await asyncio.to_thread(
        repository.grant_document_access,
        workspace_id=user.workspace_id,
        document_id=document_id,
        actor_subject=user.subject,
        is_admin="document_admin" in user.roles,
        subject=grant.subject,
        permission=grant.permission,
        granted_by=user.subject,
    )
    if not granted:
        raise HTTPException(status_code=404, detail="Document not found")


@router.delete("/{document_id}/acl/{subject}", status_code=204)
async def revoke_document_access(
    document_id: UUID,
    subject: str,
    user: AuthenticatedUser = Depends(get_current_user),  # noqa: B008
) -> None:
    _require_role(user, "document_writer", "document_admin")
    revoked = await asyncio.to_thread(
        repository.revoke_document_access,
        workspace_id=user.workspace_id,
        document_id=document_id,
        actor_subject=user.subject,
        is_admin="document_admin" in user.roles,
        subject=subject,
    )
    if not revoked:
        raise HTTPException(status_code=404, detail="Document or grant not found")


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    document_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),  # noqa: B008
) -> None:
    _require_role(user, "document_writer", "document_admin")
    storage_key = await asyncio.to_thread(
        repository.remove_document,
        workspace_id=user.workspace_id,
        document_id=document_id,
        subject=user.subject,
        actor_subject=user.subject,
        is_admin="document_admin" in user.roles,
    )
    if storage_key is None:
        raise HTTPException(status_code=404, detail="Document not found")
