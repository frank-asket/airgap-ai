from __future__ import annotations

import httpx

from app.config import settings

MAX_PDF_BYTES = 10 * 1024 * 1024
PARSER_TIMEOUT_SECONDS = 15


class DocumentValidationError(ValueError):
    pass


class DocumentParserUnavailable(RuntimeError):
    pass


def extract_pdf_text(data: bytes) -> str:
    """Send untrusted PDF bytes to the isolated parser service."""
    if len(data) > MAX_PDF_BYTES:
        raise DocumentValidationError("PDF exceeds the 10 MiB limit")
    if not data.startswith(b"%PDF-"):
        raise DocumentValidationError("Only valid PDF files are accepted")
    try:
        response = httpx.post(
            f"{settings.pdf_parser_url.rstrip('/')}/parse",
            content=data,
            headers={"content-type": "application/pdf"},
            timeout=PARSER_TIMEOUT_SECONDS,
            trust_env=False,
            follow_redirects=False,
        )
    except httpx.HTTPError as exc:
        raise DocumentParserUnavailable("PDF parser is unavailable") from exc
    if response.status_code == 422:
        try:
            detail = response.json().get("detail", "PDF could not be parsed")
        except ValueError:
            detail = "PDF could not be parsed"
        raise DocumentValidationError(str(detail))
    if response.status_code != 200:
        raise DocumentParserUnavailable("PDF parser returned an unexpected response")
    try:
        payload = response.json()
    except ValueError as exc:
        raise DocumentParserUnavailable("PDF parser returned invalid JSON") from exc
    text = payload.get("text") if isinstance(payload, dict) else None
    if not isinstance(text, str) or not text.strip():
        raise DocumentValidationError("PDF contains no extractable text")
    return text
