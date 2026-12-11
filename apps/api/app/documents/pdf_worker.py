from __future__ import annotations

import json
import sys

import fitz


def main() -> int:
    data = sys.stdin.buffer.read()
    if not data.startswith(b"%PDF-"):
        print(json.dumps({"error": "Only valid PDF files are accepted"}))
        return 2
    try:
        with fitz.open(stream=data, filetype="pdf") as document:
            if document.is_encrypted:
                print(json.dumps({"error": "Encrypted PDFs are not supported"}))
                return 2
            if document.page_count < 1 or document.page_count > 500:
                print(json.dumps({"error": "PDF page count must be between 1 and 500"}))
                return 2
            text = "\n".join(page.get_text("text") for page in document)
    except Exception:
        print(json.dumps({"error": "PDF could not be safely parsed"}))
        return 2
    if not text.strip():
        print(json.dumps({"error": "PDF contains no extractable text"}))
        return 2
    if len(text) > 1000000:
        print(json.dumps({"error": "Extracted PDF text exceeds the 1 MB limit"}))
        return 2
    print(json.dumps({"text": text}))
    return 0



if __name__ == "__main__":
    raise SystemExit(main())
