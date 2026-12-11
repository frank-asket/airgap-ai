from uuid import uuid4

import psycopg
import pytest

from app.config import settings
from app.documents.repository import (
    append_audit_event,
    check_database,
    claim_document_deletions,
    complete_document_deletion,
    grant_document_access,
    has_document_permission,
    insert_document,
    reindex_document,
    remove_document,
    revoke_document_access,
    search_chunks,
)


def assert_audit_event(actor: str, action: str, resource_id: str) -> None:
    with psycopg.connect(settings.database_audit_reader_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT 1 FROM audit_events
                   WHERE actor_subject = %s AND action = %s AND resource_id = %s""",
                (actor, action, resource_id),
            )
            assert cursor.fetchone() is not None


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
    assert_audit_event(owner, "document.upload", str(document_id))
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
        assert_audit_event(owner, "document.acl.grant", str(document_id))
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
        assert_audit_event(owner, "document.reindex", str(document_id))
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

        assert (
            revoke_document_access(
                workspace_id=workspace_id,
                document_id=document_id,
                actor_subject=owner,
                is_admin=False,
                subject=reader,
            )
            is True
        )
        assert_audit_event(owner, "document.acl.revoke", str(document_id))
        assert (
            has_document_permission(
                workspace_id=workspace_id,
                document_id=document_id,
                subject=reader,
                permission="read",
            )
            is False
        )
        assert (
            search_chunks(
                workspace_id=workspace_id,
                subject=reader,
                is_admin=False,
                embedding_model="embed-v2",
                embedding=replacement_vector,
                limit=5,
            )
            == []
        )
    finally:
        removed_storage_key = remove_document(
            workspace_id=workspace_id,
            document_id=document_id,
            subject=owner,
            actor_subject=owner,
            is_admin=False,
        )
        assert removed_storage_key == f"{document_id}.pdf"
        assert_audit_event(owner, "document.delete", str(document_id))
        with psycopg.connect(settings.database_admin_url) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """SELECT storage_key, completed_at, failed_at
                       FROM document_deletion_outbox
                       WHERE document_id = %s""",
                    (document_id,),
                )
                outbox_row = cursor.fetchone()
        assert outbox_row == (removed_storage_key, None, None)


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
    with psycopg.connect(settings.database_audit_reader_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT id FROM audit_events
                   WHERE actor_subject = %s ORDER BY id DESC LIMIT 1""",
                (actor,),
            )
            row = cursor.fetchone()
            assert row is not None
    with psycopg.connect(settings.database_admin_url) as connection:
        with connection.cursor() as cursor:
            with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
                cursor.execute(
                    "UPDATE audit_events SET action = 'tampered' WHERE id = %s",
                    (row[0],),
                )


@pytest.mark.skipif(not settings.database_url, reason="DATABASE_URL is not configured")
def test_document_insert_rolls_back_when_audit_insert_fails() -> None:
    document_id = uuid4()
    actor = f"rollback-test-{uuid4()}"
    trigger_name = "reject_rollback_test_audit_insert"
    function_name = "reject_rollback_test_audit"

    with psycopg.connect(settings.database_admin_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(f"DROP TRIGGER IF EXISTS {trigger_name} ON audit_events")
            cursor.execute(f"DROP FUNCTION IF EXISTS {function_name}()")
            cursor.execute(
                f"""CREATE FUNCTION {function_name}() RETURNS trigger AS $$
                BEGIN
                    IF NEW.actor_subject LIKE 'rollback-test-%' THEN
                        RAISE EXCEPTION 'forced audit failure';
                    END IF;
                    RETURN NEW;
                END;
                $$ LANGUAGE plpgsql"""
            )
            cursor.execute(
                f"""CREATE TRIGGER {trigger_name}
                BEFORE INSERT ON audit_events
                FOR EACH ROW EXECUTE FUNCTION {function_name}()"""
            )

    try:
        with pytest.raises(psycopg.errors.RaiseException, match="forced audit failure"):
            insert_document(
                document_id=document_id,
                workspace_id=f"rollback-{uuid4()}",
                owner_subject=actor,
                actor_subject=actor,
                title="Rollback test",
                original_filename="rollback-test.pdf",
                content_sha256="b" * 64,
                storage_key=f"{document_id}.pdf",
                embedding_model="embed-v1",
                chunks=["Synthetic rollback test."],
                embeddings=[[0.1, 0.2, 0.3]],
            )
    finally:
        with psycopg.connect(settings.database_admin_url) as connection:
            with connection.cursor() as cursor:
                cursor.execute(f"DROP TRIGGER IF EXISTS {trigger_name} ON audit_events")
                cursor.execute(f"DROP FUNCTION IF EXISTS {function_name}()")

    with psycopg.connect(settings.database_admin_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM documents WHERE id = %s", (document_id,))
            assert cursor.fetchone() is None
            cursor.execute(
                "SELECT 1 FROM document_chunks WHERE document_id = %s",
                (document_id,),
            )
            assert cursor.fetchone() is None


@pytest.mark.skipif(not settings.database_url, reason="DATABASE_URL is not configured")
def test_audit_events_reject_truncate() -> None:
    with psycopg.connect(settings.database_admin_url) as connection:
        with connection.cursor() as cursor:
            with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
                cursor.execute("TRUNCATE audit_events")


@pytest.mark.skipif(not settings.database_url, reason="DATABASE_URL is not configured")
def test_application_role_has_no_audit_read_or_mutation_privileges() -> None:
    with psycopg.connect(settings.database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT current_user,
                          has_table_privilege(current_user, 'audit_events', 'INSERT'),
                          has_table_privilege(current_user, 'audit_events', 'SELECT'),
                          has_table_privilege(current_user, 'audit_events', 'UPDATE'),
                          has_table_privilege(current_user, 'audit_events', 'DELETE'),
                          has_table_privilege(
                              current_user, 'audit_events', 'TRUNCATE'
                          ),
                          has_column_privilege(
                              current_user, 'documents', 'embedding_model', 'UPDATE'
                          ),
                          has_column_privilege(
                              current_user, 'documents', 'owner_subject', 'UPDATE'
                          ),
                          has_column_privilege(
                              current_user, 'document_acl', 'permission', 'UPDATE'
                          ),
                          has_column_privilege(
                              current_user, 'document_chunks', 'content', 'UPDATE'
                          )"""
            )
            row = cursor.fetchone()
    assert row == (
        "airgap_app",
        True,
        False,
        False,
        False,
        False,
        True,
        False,
        True,
        False,
    )


@pytest.mark.skipif(
    not settings.database_audit_reader_url,
    reason="DATABASE_AUDIT_READER_URL is not configured",
)
def test_audit_reader_is_read_only_and_cannot_access_documents() -> None:
    with psycopg.connect(settings.database_audit_reader_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT current_user,
                          has_table_privilege(current_user, 'audit_events', 'SELECT'),
                          has_table_privilege(current_user, 'audit_events', 'INSERT'),
                          has_table_privilege(current_user, 'audit_events', 'UPDATE'),
                          has_table_privilege(current_user, 'audit_events', 'DELETE'),
                          has_table_privilege(current_user, 'audit_events', 'TRUNCATE'),
                          has_table_privilege(current_user, 'documents', 'SELECT')"""
            )
            row = cursor.fetchone()
    assert row == ("airgap_audit_reader", True, False, False, False, False, False)


@pytest.mark.skipif(not settings.database_url, reason="DATABASE_URL is not configured")
def test_deletion_outbox_claims_and_completes_jobs() -> None:
    document_id = uuid4()
    workspace_id = f"outbox-{uuid4()}"
    actor = f"outbox-worker-{uuid4()}"
    storage_key = f"{document_id}.pdf"
    insert_document(
        document_id=document_id,
        workspace_id=workspace_id,
        owner_subject=actor,
        actor_subject=actor,
        title="Synthetic outbox policy",
        original_filename="outbox-policy.pdf",
        content_sha256="c" * 64,
        storage_key=storage_key,
        embedding_model="embed-v1",
        chunks=["Synthetic outbox test."],
        embeddings=[[0.1, 0.2, 0.3]],
    )
    assert (
        remove_document(
            workspace_id=workspace_id,
            document_id=document_id,
            subject=actor,
            actor_subject=actor,
            is_admin=False,
        )
        == storage_key
    )

    claimed = claim_document_deletions(batch_size=100, lease_seconds=30)
    target_jobs = [job for job in claimed if job[1] == storage_key]
    assert len(target_jobs) == 1
    for job_id, _, _ in claimed:
        complete_document_deletion(job_id=job_id)

    with psycopg.connect(settings.database_admin_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT completed_at, failed_at
                   FROM document_deletion_outbox
                   WHERE document_id = %s""",
                (document_id,),
            )
            row = cursor.fetchone()
    assert row is not None
    assert row[0] is not None
    assert row[1] is None


@pytest.mark.skipif(not settings.database_url, reason="DATABASE_URL is not configured")
def test_document_delete_rolls_back_when_audit_insert_fails() -> None:
    document_id = uuid4()
    workspace_id = f"delete-rollback-{uuid4()}"
    actor = f"delete-rollback-{uuid4()}"
    trigger_name = "reject_delete_rollback_audit_insert"
    function_name = "reject_delete_rollback_audit"

    insert_document(
        document_id=document_id,
        workspace_id=workspace_id,
        owner_subject=actor,
        actor_subject=actor,
        title="Synthetic deletion rollback",
        original_filename="deletion-rollback.pdf",
        content_sha256="d" * 64,
        storage_key=f"{document_id}.pdf",
        embedding_model="embed-v1",
        chunks=["Synthetic deletion rollback test."],
        embeddings=[[0.1, 0.2, 0.3]],
    )
    with psycopg.connect(settings.database_admin_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(f"DROP TRIGGER IF EXISTS {trigger_name} ON audit_events")
            cursor.execute(f"DROP FUNCTION IF EXISTS {function_name}()")
            cursor.execute(
                f"""CREATE FUNCTION {function_name}() RETURNS trigger AS $$
                BEGIN
                    IF NEW.actor_subject LIKE 'delete-rollback-%'
                       AND NEW.action = 'document.delete' THEN
                        RAISE EXCEPTION 'forced deletion audit failure';
                    END IF;
                    RETURN NEW;
                END;
                $$ LANGUAGE plpgsql"""
            )
            cursor.execute(
                f"""CREATE TRIGGER {trigger_name}
                BEFORE INSERT ON audit_events
                FOR EACH ROW EXECUTE FUNCTION {function_name}()"""
            )

    try:
        with pytest.raises(
            psycopg.errors.RaiseException, match="forced deletion audit failure"
        ):
            remove_document(
                workspace_id=workspace_id,
                document_id=document_id,
                subject=actor,
                actor_subject=actor,
                is_admin=False,
            )
    finally:
        with psycopg.connect(settings.database_admin_url) as connection:
            with connection.cursor() as cursor:
                cursor.execute(f"DROP TRIGGER IF EXISTS {trigger_name} ON audit_events")
                cursor.execute(f"DROP FUNCTION IF EXISTS {function_name}()")

    with psycopg.connect(settings.database_admin_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM documents WHERE id = %s", (document_id,))
            assert cursor.fetchone() is not None
            cursor.execute(
                "SELECT 1 FROM document_deletion_outbox WHERE document_id = %s",
                (document_id,),
            )
            assert cursor.fetchone() is None

    assert (
        remove_document(
            workspace_id=workspace_id,
            document_id=document_id,
            subject=actor,
            actor_subject=actor,
            is_admin=False,
        )
        == f"{document_id}.pdf"
    )



@pytest.mark.skipif(not settings.database_url, reason="DATABASE_URL is not configured")
def test_workspace_storage_quota_is_transactionally_enforced() -> None:
    from app.documents.repository import WorkspaceQuotaExceeded

    workspace_id = f"quota-{uuid4()}"
    owner = f"quota-owner-{uuid4()}"
    first_id = uuid4()
    second_id = uuid4()
    try:
        insert_document(
            document_id=first_id,
            workspace_id=workspace_id,
            owner_subject=owner,
            actor_subject=owner,
            title="First synthetic file",
            original_filename="first.pdf",
            content_sha256="c" * 64,
            storage_key=f"{first_id}.pdf",
            embedding_model="embed-v1",
            chunks=["synthetic quota test"],
            embeddings=[[0.1, 0.2, 0.3]],
            byte_size=60,
            workspace_quota_bytes=100,
        )
        with pytest.raises(WorkspaceQuotaExceeded):
            insert_document(
                document_id=second_id,
                workspace_id=workspace_id,
                owner_subject=owner,
                actor_subject=owner,
                title="Second synthetic file",
                original_filename="second.pdf",
                content_sha256="d" * 64,
                storage_key=f"{second_id}.pdf",
                embedding_model="embed-v1",
                chunks=["synthetic quota test"],
                embeddings=[[0.1, 0.2, 0.3]],
                byte_size=50,
                workspace_quota_bytes=100,
            )
        remove_document(
            workspace_id=workspace_id,
            document_id=first_id,
            subject=owner,
            actor_subject=owner,
            is_admin=False,
        )
        with pytest.raises(WorkspaceQuotaExceeded):
            insert_document(
                document_id=second_id,
                workspace_id=workspace_id,
                owner_subject=owner,
                actor_subject=owner,
                title="Second synthetic file after delete",
                original_filename="second.pdf",
                content_sha256="d" * 64,
                storage_key=f"{second_id}.pdf",
                embedding_model="embed-v1",
                chunks=["synthetic quota test"],
                embeddings=[[0.1, 0.2, 0.3]],
                byte_size=50,
                workspace_quota_bytes=100,
            )
    finally:
        remove_document(
            workspace_id=workspace_id,
            document_id=first_id,
            subject=owner,
            actor_subject=owner,
            is_admin=False,
        )


@pytest.mark.skipif(not settings.database_url, reason="DATABASE_URL is not configured")
def test_upload_rate_limit_is_shared_and_enforced() -> None:
    from app.documents.repository import (
        UploadRateLimitExceeded,
        check_upload_rate_limit,
    )

    workspace_id = f"rate-{uuid4()}"
    subject = f"rate-subject-{uuid4()}"
    check_upload_rate_limit(workspace_id=workspace_id, subject=subject, limit=2)
    check_upload_rate_limit(workspace_id=workspace_id, subject=subject, limit=2)
    with pytest.raises(UploadRateLimitExceeded):
        check_upload_rate_limit(workspace_id=workspace_id, subject=subject, limit=2)
