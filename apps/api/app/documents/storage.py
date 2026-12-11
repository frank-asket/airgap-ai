import os
from pathlib import Path
from uuid import UUID

from app.config import settings


def document_path(document_id: UUID) -> Path:
    root = Path(settings.document_storage_path).resolve()
    return root / f"{document_id}.pdf"


def save_document(document_id: UUID, data: bytes) -> str:
    path = document_path(document_id)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(data)
    except OSError:
        path.unlink(missing_ok=True)
        raise
    return path.name


def read_document(document_id: UUID) -> bytes:
    return document_path(document_id).read_bytes()


def delete_document(storage_key: str) -> None:
    if Path(storage_key).name != storage_key or not storage_key.endswith(".pdf"):
        raise ValueError("Invalid document storage key")
    path = (Path(settings.document_storage_path).resolve() / storage_key).resolve()
    if path.parent != Path(settings.document_storage_path).resolve():
        raise ValueError("Invalid document storage path")
    path.unlink(missing_ok=True)
