from io import BytesIO

import fitz


class DocumentValidationError(ValueError):
    pass


def extract_pdf_text(data: bytes) -> str:
    """Extract text from a PDF held in memory; never trust its filename."""
    if not data.startswith(b"%PDF-"):
        raise DocumentValidationError("Only valid PDF files are accepted")
    try:
        with fitz.open(stream=BytesIO(data), filetype="pdf") as document:
            if document.is_encrypted:
                raise DocumentValidationError("Encrypted PDFs are not supported")
            if document.page_count < 1 or document.page_count > 500:
                raise DocumentValidationError(
                    "PDF page count must be between 1 and 500"
                )
            text = "\n".join(page.get_text("text") for page in document)
    except DocumentValidationError:
        raise
    except (fitz.FileDataError, RuntimeError, ValueError) as exc:
        raise DocumentValidationError("PDF could not be safely parsed") from exc

    if not text.strip():
        raise DocumentValidationError("PDF contains no extractable text")
    return text
