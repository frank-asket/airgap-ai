from __future__ import annotations

import socket

from app.config import settings


class MalwareDetected(ValueError):
    pass


class ScannerUnavailable(RuntimeError):
    pass


def scan_document(data: bytes) -> None:
    """Scan bytes through the local ClamAV INSTREAM protocol; fail closed."""
    if not settings.clamav_host or settings.clamav_port <= 0:
        raise ScannerUnavailable("Malware scanner is not configured")
    try:
        with socket.create_connection(
            (settings.clamav_host, settings.clamav_port),
            timeout=settings.clamav_timeout_seconds,
        ) as connection:
            connection.settimeout(settings.clamav_timeout_seconds)
            connection.sendall(b"zINSTREAM\0")
            view = memoryview(data)
            for offset in range(0, len(data), 1024 * 1024):
                block = view[offset : offset + 1024 * 1024]
                connection.sendall(len(block).to_bytes(4, "big"))
                connection.sendall(block)
            connection.sendall((0).to_bytes(4, "big"))
            response = bytearray()
            while len(response) < 4096:
                part = connection.recv(4096 - len(response))
                if not part:
                    break
                response.extend(part)
                if b"\0" in part:
                    break
    except OSError as exc:
        raise ScannerUnavailable("Malware scanner is unavailable") from exc
    verdict = bytes(response).strip(b"\0").decode("utf-8", errors="replace")
    if verdict.endswith(" FOUND"):
        raise MalwareDetected("Uploaded file was flagged as malicious")
    if not verdict.endswith(" OK"):
        raise ScannerUnavailable("Malware scanner returned no clean verdict")
