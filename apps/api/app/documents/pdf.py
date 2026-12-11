from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

MAX_PDF_BYTES = 10 * 1024 * 1024
PARSER_TIMEOUT_SECONDS = 12


class DocumentValidationError(ValueError):
    pass


class DocumentParserUnavailable(RuntimeError):
    pass


def _limit_parser_resources() -> None:
    """Apply process resource limits before parsing untrusted PDF bytes."""
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
        resource.setrlimit(
            resource.RLIMIT_AS, (768 * 1024 * 1024, 768 * 1024 * 1024)
        )
        resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
        resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    except (ImportError, OSError, ValueError):
        pass


def extract_pdf_text(data: bytes) -> str:
    """Parse untrusted PDF bytes in a resource-limited child process."""
    if len(data) > MAX_PDF_BYTES:
        raise DocumentValidationError("PDF exceeds the 10 MiB limit")
    if not data.startswith(b"%PDF-"):
        raise DocumentValidationError("Only valid PDF files are accepted")
    worker = Path(__file__).with_name("pdf_worker.py")
    try:
        result = subprocess.run(
            [sys.executable, str(worker)],
            input=data,
            capture_output=True,
            check=False,
            timeout=PARSER_TIMEOUT_SECONDS,
            preexec_fn=_limit_parser_resources if os.name == "posix" else None,
        )
    except subprocess.TimeoutExpired as exc:
        raise DocumentValidationError(
            "PDF parsing exceeded its time limit"
        ) from exc
    except OSError as exc:
        raise DocumentParserUnavailable("PDF parser could not be started") from exc
    try:
        payload = json.loads(result.stdout.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise DocumentParserUnavailable(
            "PDF parser returned an invalid response"
        ) from exc
    if result.returncode != 0 or "error" in payload:
        raise DocumentValidationError(
            str(payload.get("error", "PDF could not be safely parsed"))
        )
    text = payload.get("text")
    if not isinstance(text, str) or not text.strip():
        raise DocumentValidationError("PDF contains no extractable text")
    return text
