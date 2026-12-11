import fitz
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.documents.chunking import chunk_text
from app.documents.pdf import DocumentValidationError, extract_pdf_text
from app.main import app
from app.routes import documents


def make_pdf(text: str) -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    data = document.tobytes()
    document.close()
    return data


def test_chunk_text_normalizes_whitespace_and_bounds_chunks() -> None:
    text = " ".join(f"word{i}" for i in range(300))

    chunks = chunk_text(text, max_chars=100, overlap_chars=20)

    assert len(chunks) > 1
    assert all(0 < len(chunk) <= 100 for chunk in chunks)
    assert chunks[0] in text


def test_chunk_text_rejects_invalid_overlap() -> None:
    with pytest.raises(ValueError, match="overlap"):
        chunk_text("text", max_chars=10, overlap_chars=10)


def test_extract_pdf_text_reads_text_from_pdf() -> None:
    assert "Synthetic policy" in extract_pdf_text(make_pdf("Synthetic policy"))


@pytest.mark.parametrize("payload", [b"not a pdf", b"%PDF-invalid"])
def test_extract_pdf_text_rejects_invalid_pdf(payload: bytes) -> None:
    with pytest.raises(DocumentValidationError):
        extract_pdf_text(payload)


def test_extract_pdf_text_rejects_scanned_or_empty_pdf() -> None:
    document = fitz.open()
    document.new_page()
    payload = document.tobytes()
    document.close()

    with pytest.raises(DocumentValidationError, match="no extractable text"):
        extract_pdf_text(payload)


def test_document_api_is_disabled_without_operator_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(documents, "settings", Settings(document_api_key=""))
    with TestClient(app) as client:
        response = client.get(
            "/v1/documents/search",
            params={"q": "policy"},
            headers={"X-Workspace-ID": "demo"},
        )

    assert response.status_code == 503


def test_document_api_rejects_invalid_operator_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        documents,
        "settings",
        Settings(document_api_key="expected-secret"),
    )
    with TestClient(app) as client:
        response = client.get(
            "/v1/documents/search",
            params={"q": "policy"},
            headers={"X-Workspace-ID": "demo", "X-API-Key": "wrong-secret"},
        )

    assert response.status_code == 401
