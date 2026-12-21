#!/usr/bin/env python3
"""Deterministic Ollama stub used by the end-to-end CI job."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CHAT_MODEL = os.getenv("STUB_CHAT_MODEL", "ci-chat")
EMBEDDING_MODEL = os.getenv("STUB_EMBEDDING_MODEL", "ci-embed")
HOST = os.getenv("STUB_HOST", "127.0.0.1")
PORT = int(os.getenv("STUB_PORT", "11434"))
EMBEDDING_DIMENSIONS = 768
ANSWER = "Employees must submit itemized expense claims within 30 calendar days [S1]."


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return

    def _send(self, status: int, payload: dict[str, object]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/api/tags":
            self._send(
                200,
                {"models": [{"name": CHAT_MODEL}, {"name": EMBEDDING_MODEL}]},
            )
            return
        self._send(404, {"error": "not found"})

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length) or b"{}")
        if self.path == "/api/embed":
            inputs = payload.get("input", [])
            if isinstance(inputs, str):
                inputs = [inputs]
            self._send(
                200,
                {"embeddings": [[0.1] * EMBEDDING_DIMENSIONS for _ in inputs]},
            )
            return
        if self.path == "/api/chat":
            self._send(
                200,
                {
                    "model": payload.get("model", CHAT_MODEL),
                    "message": {"role": "assistant", "content": ANSWER},
                    "done": True,
                },
            )
            return
        self._send(404, {"error": "not found"})


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Ollama stub listening on http://{HOST}:{PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
