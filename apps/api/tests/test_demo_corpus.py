import fitz

from app.demo_corpus import DEMO_DOCUMENTS, build_pdf


def test_demo_corpus_covers_both_industries_and_distinct_audiences() -> None:
    assert {document.industry for document in DEMO_DOCUMENTS} == {
        "finance",
        "healthcare",
    }
    assert len(DEMO_DOCUMENTS) == 4
    assert len({document.audience for document in DEMO_DOCUMENTS}) == 4


def test_generated_demo_pdfs_are_valid_and_explicitly_synthetic() -> None:
    for document in DEMO_DOCUMENTS:
        data = build_pdf(document)
        assert data.startswith(b"%PDF-")
        with fitz.open(stream=data, filetype="pdf") as pdf:
            extracted = "\n".join(page.get_text() for page in pdf)
        pdf_title = document.title.replace("—", "-").replace("–", "-")
        assert pdf_title in extracted
        assert "SYNTHETIC TRAINING DOCUMENT" in extracted
        assert len(extracted) > 300
