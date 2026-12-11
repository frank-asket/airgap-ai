from fastapi.testclient import TestClient

import httpx
import pytest

from app.documents.chunking import chunk_text
from app.documents.pdf import (
    DocumentParserUnavailable,
    DocumentValidationError,
    extract_pdf_text,
)
from app.main import app


def test_chunk_text_normalizes_whitespace_and_bounds_chunks() -> None:
    text = " ".join(f"word{i}" for i in range(300))

    chunks = chunk_text(text, max_chars=100, overlap_chars=20)

    assert len(chunks) > 1
    assert all(0 < len(chunk) <= 100 for chunk in chunks)
    assert chunks[0] in text


def test_chunk_text_rejects_invalid_overlap() -> None:
    with pytest.raises(ValueError, match="overlap"):
        chunk_text("text", max_chars=10, overlap_chars=10)


def test_extract_pdf_text_uses_isolated_parser(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.documents import pdf

    class Response:
        status_code = 200

        def json(self) -> dict[str, str]:
            return {"text": "Synthetic policy"}

    monkeypatch.setattr(pdf.httpx, "post", lambda *args, **kwargs: Response())
    assert "Synthetic policy" in extract_pdf_text(b"%PDF-synthetic")


def test_extract_pdf_text_rejects_invalid_header() -> None:
    with pytest.raises(DocumentValidationError):
        extract_pdf_text(b"not a pdf")


def test_extract_pdf_text_rejects_unavailable_parser(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.documents import pdf

    def unavailable(*args: object, **kwargs: object) -> object:
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(pdf.httpx, "post", unavailable)
    with pytest.raises(DocumentParserUnavailable):
        extract_pdf_text(b"%PDF-synthetic")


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
            return b"stream: OK\0"

    fake = FakeSocket()
    monkeypatch.setattr(
        scanning.socket, "create_connection", lambda *args, **kwargs: fake
    )
    scanning.scan_document(b"synthetic PDF")
    assert fake.sent[0] == b"zINSTREAM\0"
    assert fake.sent[-1] == b"\0\0\0\0"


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
            return b"stream: Eicar-Test-Signature FOUND\0"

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


@pytest.mark.skipif(
    __import__("os").getenv("CLAMAV_INTEGRATION") != "1",
    reason="Live ClamAV integration is enabled only in CI",
)
def test_live_clamav_detects_eicar_signature() -> None:
    from app.documents.scanning import MalwareDetected, scan_document

    eicar = (
        b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!"
        b"$H+H*"
    )
    with pytest.raises(MalwareDetected):
        scan_document(eicar)


@pytest.mark.skipif(
    __import__("os").getenv("CLAMAV_INTEGRATION") != "1",
    reason="Live ClamAV integration is enabled only in CI",
)
def test_live_clamav_accepts_clean_content() -> None:
    from app.documents.scanning import scan_document

    scan_document(b"synthetic clean enterprise policy text")


def test_upload_request_body_limit_rejects_oversized_multipart_before_auth() -> None:
    from app.security.upload_limits import MAX_UPLOAD_REQUEST_BYTES

    with TestClient(app) as client:
        response = client.post(
            "/v1/documents",
            content=b"x" * (MAX_UPLOAD_REQUEST_BYTES + 1),
            headers={"content-type": "multipart/form-data; boundary=synthetic"},
        )

    assert response.status_code == 413
