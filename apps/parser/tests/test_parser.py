from fastapi.testclient import TestClient
import fitz

from parser import app


def make_pdf(text: str) -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), text)
    payload = document.tobytes()
    document.close()
    return payload


def test_parser_extracts_synthetic_pdf_text() -> None:
    with TestClient(app) as client:
        response = client.post("/parse", content=make_pdf("Synthetic policy"))
    assert response.status_code == 200
    assert "Synthetic policy" in response.json()["text"]


def test_parser_rejects_invalid_pdf() -> None:
    with TestClient(app) as client:
        response = client.post("/parse", content=b"%PDF-invalid")
    assert response.status_code == 422


def test_parser_rejects_empty_pdf() -> None:
    document = fitz.open()
    document.new_page()
    payload = document.tobytes()
    document.close()
    with TestClient(app) as client:
        response = client.post("/parse", content=payload)
    assert response.status_code == 422


def test_parser_rejects_oversized_pdf() -> None:
    with TestClient(app) as client:
        response = client.post("/parse", content=b"%PDF-" + b"x" * (10 * 1024 * 1024))
    assert response.status_code == 413
