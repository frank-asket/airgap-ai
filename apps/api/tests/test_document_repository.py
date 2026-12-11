from uuid import uuid4

import pytest

from app.config import settings
from app.documents.repository import (
    check_database,
    insert_document,
    remove_document,
    search_chunks,
)


@pytest.mark.skipif(not settings.database_url, reason="DATABASE_URL is not configured")
def test_document_repository_indexes_searches_and_deletes_by_workspace() -> None:
    assert check_database() is True
    document_id = uuid4()
    workspace_id = f"test-{uuid4()}"
    vector = [0.1, 0.2, 0.3]

    insert_document(
        document_id=document_id,
        workspace_id=workspace_id,
        title="Synthetic policy",
        original_filename="synthetic-policy.pdf",
        content_sha256="a" * 64,
        storage_key=f"{document_id}.pdf",
        chunks=["Synthetic retention policy text."],
        embeddings=[vector],
    )
    try:
        results = search_chunks(
            workspace_id=workspace_id,
            embedding=vector,
            limit=5,
        )
        other_workspace_results = search_chunks(
            workspace_id=f"other-{uuid4()}",
            embedding=vector,
            limit=5,
        )

        assert len(results) == 1
        assert results[0]["document_id"] == str(document_id)
        assert results[0]["snippet"] == "Synthetic retention policy text."
        assert results[0]["similarity"] == pytest.approx(1.0)
        assert other_workspace_results == []
    finally:
        remove_document(workspace_id=workspace_id, document_id=document_id)
