from uuid import uuid4

import pytest

from app.config import settings
from app.documents.repository import (
    check_database,
    insert_document,
    reindex_document,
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
        embedding_model="embed-v1",
        chunks=["Synthetic retention policy text."],
        embeddings=[vector],
    )
    try:
        results = search_chunks(
            workspace_id=workspace_id,
            embedding_model="embed-v1",
            embedding=vector,
            limit=5,
        )
        other_workspace_results = search_chunks(
            workspace_id=f"other-{uuid4()}",
            embedding_model="embed-v1",
            embedding=vector,
            limit=5,
        )

        assert len(results) == 1
        assert results[0]["document_id"] == str(document_id)
        assert results[0]["snippet"] == "Synthetic retention policy text."
        assert results[0]["similarity"] == pytest.approx(1.0)
        assert other_workspace_results == []

        replacement_vector = [0.3, 0.2, 0.1]
        assert (
            reindex_document(
                document_id=document_id,
                workspace_id=workspace_id,
                embedding_model="embed-v2",
                chunks=["Updated synthetic policy text."],
                embeddings=[replacement_vector],
            )
            is True
        )
        assert (
            search_chunks(
                workspace_id=workspace_id,
                embedding_model="embed-v1",
                embedding=vector,
                limit=5,
            )
            == []
        )
        reindexed_results = search_chunks(
            workspace_id=workspace_id,
            embedding_model="embed-v2",
            embedding=replacement_vector,
            limit=5,
        )
        assert len(reindexed_results) == 1
        assert reindexed_results[0]["snippet"] == "Updated synthetic policy text."
    finally:
        removed_storage_key = remove_document(
            workspace_id=workspace_id,
            document_id=document_id,
        )
        assert removed_storage_key == f"{document_id}.pdf"
