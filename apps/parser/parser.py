from __future__ import annotations

import fitz
from fastapi import FastAPI, HTTPException, Request

MAX_PDF_BYTES = 10 * 1024 * 1024
MAX_PAGES = 500
MAX_EXTRACTED_CHARS = 1_000_000

app = FastAPI(title="AirGap AI isolated PDF parser")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/parse")
async def parse_pdf(request: Request) -> dict[str, str]:
    data = bytearray()
    async for part in request.stream():
        data.extend(part)
        if len(data) > MAX_PDF_BYTES:
            raise HTTPException(status_code=413, detail="PDF exceeds the 10 MiB limit")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(status_code=422, detail="Only valid PDF files are accepted")
    try:
        with fitz.open(stream=bytes(data), filetype="pdf") as document:
            if document.is_encrypted:
                raise HTTPException(status_code=422, detail="Encrypted PDFs are not supported")
            if document.page_count < 1 or document.page_count > MAX_PAGES:
                raise HTTPException(
                    status_code=422,
                    detail="PDF page count must be between 1 and 500",
                )
            extracted = "\n".join(page.get_text("text") for page in document)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=422, detail="PDF could not be safely parsed") from exc
    if not extracted.strip():
        raise HTTPException(status_code=422, detail="PDF contains no extractable text")
    if len(extracted) > MAX_EXTRACTED_CHARS:
        raise HTTPException(status_code=413, detail="Extracted PDF text exceeds the 1 MB limit")
    return {"text": extracted}
