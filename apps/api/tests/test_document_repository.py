from uuid import uuid4

import psycopg
import pytest

from app.config import settings
from app.documents.repository import (
    append_audit_event,
    check_database,
    grant_document_access,
    has_document_permission,
    insert_document,
    reindex_document,
    remove_document,
    revoke_document_access,
    search_chunks,
)


@pytest.mark.skipif(not settings.database_url, reason="DATABASE_URL is not configured")
def test_document_repository_enforces_workspace_and_document_acl() -> None:
    assert check_database() is True
    document_id = uuid4()
    workspace_id = f"test-{uuid4()}"
    owner = f"owner-{uuid4()}"
    reader = f"reader-{uuid4()}"
    stranger = f"stranger-{uuid4()}"
    vector = [0.1, 0.2, 0.3]

    insert_document(
        document_id=document_id,
        workspace_id=workspace_id,
        owner_subject=owner,
        actor_subject=owner,
        title="Synthetic policy",
        original_filename="synthetic-policy.pdf",
        content_sha256="a" * 64,
        storage_key=f"{document_id}.pdf",
        embedding_model="embed-v1",
        chunks=["Synthetic retention policy text."],
        embeddings=[vector],
    )
    try:
        assert search_chunks(
            workspace_id=workspace_id,
            subject=owner,
            is_admin=False,
            embedding_model="embed-v1",
            embedding=vector,
            limit=5,
        )[0]["document_id"] == str(document_id)
        assert (
            search_chunks(
                workspace_id=workspace_id,
                subject=stranger,
                is_admin=False,
                embedding_model="embed-v1",
                embedding=vector,
                limit=5,
            )
            == []
        )
        assert (
            search_chunks(
                workspace_id=f"other-{uuid4()}",
                subject=owner,
                is_admin=True,
                embedding_model="embed-v1",
                embedding=vector,
                limit=5,
            )
            == []
        )

        assert (
            grant_document_access(
                workspace_id=workspace_id,
                document_id=document_id,
                actor_subject=owner,
                is_admin=False,
                subject=reader,
                permission="read",
                granted_by=owner,
            )
            is True
        )
        assert (
            has_document_permission(
                workspace_id=workspace_id,
                document_id=document_id,
                subject=reader,
                permission="read",
            )
            is True
        )
        assert (
            has_document_permission(
                workspace_id=workspace_id,
                document_id=document_id,
                subject=reader,
                permission="write",
            )
            is False
        )
        assert search_chunks(
            workspace_id=workspace_id,
            subject=reader,
            is_admin=False,
            embedding_model="embed-v1",
            embedding=vector,
            limit=5,
        )[0]["document_id"] == str(document_id)

        replacement_vector = [0.3, 0.2, 0.1]
        assert (
            reindex_document(
                document_id=document_id,
                workspace_id=workspace_id,
                subject=reader,
                actor_subject=reader,
                is_admin=False,
                embedding_model="embed-v2",
                chunks=["Updated synthetic policy text."],
                embeddings=[replacement_vector],
            )
            is False
        )
        assert (
            reindex_document(
                document_id=document_id,
                workspace_id=workspace_id,
                subject=owner,
                actor_subject=owner,
                is_admin=False,
                embedding_model="embed-v2",
                chunks=["Updated synthetic policy text."],
                embeddings=[replacement_vector],
            )
            is True
        )
        assert (
            search_chunks(
                workspace_id=workspace_id,
                subject=reader,
                is_admin=False,
                embedding_model="embed-v1",
                embedding=vector,
                limit=5,
            )
            == []
        )
        reindexed_results = search_chunks(
            workspace_id=workspace_id,
            subject=reader,
            is_admin=False,
            embedding_model="embed-v2",
            embedding=replacement_vector,
            limit=5,
        )
        assert len(reindexed_results) == 1
        assert reindexed_results[0]["snippet"] == "Updated synthetic policy text."

        assert revoke_document_access(
            workspace_id=workspace_id,
            document_id=document_id,
            actor_subject=owner,
            is_admin=False,
            subject=reader,
        ) is True
        assert has_document_permission(
            workspace_id=workspace_id,
            document_id=document_id,
            subject=reader,
            permission="read",
        ) is False
        assert search_chunks(
            workspace_id=workspace_id,
            subject=reader,
            is_admin=False,
            embedding_model="embed-v2",
            embedding=replacement_vector,
            limit=5,
        ) == []
    finally:
        removed_storage_key = remove_document(
            workspace_id=workspace_id,
            document_id=document_id,
            subject=owner,
            actor_subject=owner,
            is_admin=False,
        )
        assert removed_storage_key == f"{document_id}.pdf"


@pytest.mark.skipif(not settings.database_url, reason="DATABASE_URL is not configured")
def test_audit_events_are_append_only() -> None:
    actor = f"audit-test-{uuid4()}"
    append_audit_event(
        workspace_id="test-workspace",
        actor_subject=actor,
        action="document.test",
        resource_type="test",
        event_metadata={"synthetic": True},
    )
    with psycopg.connect(settings.database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT id FROM audit_events
                   WHERE actor_subject = %s ORDER BY id DESC LIMIT 1""",
                (actor,),
            )
            row = cursor.fetchone()
            assert row is not None
            with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
                cursor.execute(
                    "UPDATE audit_events SET action = 'tampered' WHERE id = %s",
                    (row[0],),
                )
