import fitz
import pytest
from fastapi.testclient import TestClient

from app.documents.chunking import chunk_text
from app.documents.pdf import DocumentValidationError, extract_pdf_text
from app.main import app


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


def test_document_api_requires_oidc_bearer_token() -> None:
    with TestClient(app) as client:
        response = client.get("/v1/documents/search", params={"q": "policy"})

    assert response.status_code == 503


def test_pdf_parser_rejects_uploads_over_limit() -> None:
    from app.documents.pdf import MAX_PDF_BYTES

    with pytest.raises(DocumentValidationError, match="10 MiB"):
        extract_pdf_text(b"%PDF-" + b"x" * MAX_PDF_BYTES)


def test_scanner_accepts_only_clean_verdict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.documents import scanning

    class FakeSocket:
        def __init__(self) -> None:
            self.sent: list[bytes] = []

        def __enter__(self) -> "FakeSocket":
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def settimeout(self, value: float) -> None:
            pass

        def sendall(self, value: bytes) -> None:
            self.sent.append(value)

        def recv(self, size: int) -> bytes:
            return b"stream: OK\\0"

    fake = FakeSocket()
    monkeypatch.setattr(
        scanning.socket, "create_connection", lambda *args, **kwargs: fake
    )
    scanning.scan_document(b"synthetic PDF")
    assert fake.sent[0] == b"zINSTREAM\\0"
    assert fake.sent[-1] == b"\\0\\0\\0\\0"


def test_scanner_rejects_malware_verdict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.documents import scanning

    class FakeSocket:
        def __enter__(self) -> "FakeSocket":
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def settimeout(self, value: float) -> None:
            pass

        def sendall(self, value: bytes) -> None:
            pass

        def recv(self, size: int) -> bytes:
            return b"stream: Eicar-Test-Signature FOUND\\0"

    monkeypatch.setattr(
        scanning.socket, "create_connection", lambda *args, **kwargs: FakeSocket()
    )
    with pytest.raises(scanning.MalwareDetected):
        scanning.scan_document(b"synthetic test signature")


def test_scanner_fails_closed_when_daemon_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.documents import scanning

    def unavailable(*args: object, **kwargs: object) -> object:
        raise OSError("connection refused")

    monkeypatch.setattr(scanning.socket, "create_connection", unavailable)
    with pytest.raises(scanning.ScannerUnavailable):
        scanning.scan_document(b"synthetic PDF")
