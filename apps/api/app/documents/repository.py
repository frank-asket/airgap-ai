import math
from typing import Any
from uuid import UUID

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb

from app.config import settings


class UploadRateLimitExceeded(RuntimeError):
    pass


class WorkspaceQuotaExceeded(RuntimeError):
    pass


class WorkspaceQuotaUnverified(RuntimeError):
    pass


def _connect() -> psycopg.Connection[Any]:
    connection = psycopg.connect(settings.database_url)
    register_vector(connection)
    return connection


def _validate_embeddings(chunks: list[str], embeddings: list[list[float]]) -> None:
    if len(chunks) != len(embeddings) or not chunks:
        raise ValueError("Each document chunk must have exactly one embedding")
    dimensions = {len(vector) for vector in embeddings}
    if len(dimensions) != 1 or 0 in dimensions:
        raise ValueError("Embedding vectors must have one consistent dimension")
    if any(not math.isfinite(value) for vector in embeddings for value in vector):
        raise ValueError("Embedding vectors must contain finite values")


def _insert_chunks(
    cursor: psycopg.Cursor[Any],
    document_id: UUID,
    workspace_id: str,
    chunks: list[str],
    embeddings: list[list[float]],
) -> None:
    for index, (content, embedding) in enumerate(zip(chunks, embeddings, strict=True)):
        cursor.execute(
            """INSERT INTO document_chunks
            (id, document_id, workspace_id, chunk_index, content, embedding)
            VALUES (gen_random_uuid(), %s, %s, %s, %s, %s)""",
            (document_id, workspace_id, index, content, Vector(embedding)),
        )


def _insert_audit_event(
    cursor: psycopg.Cursor[Any],
    *,
    workspace_id: str,
    actor_subject: str,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    event_metadata: dict[str, object] | None = None,
) -> None:
    """Write an audit event inside the caller's business transaction."""
    cursor.execute(
        """INSERT INTO audit_events
           (workspace_id, actor_subject, action, resource_type,
            resource_id, event_metadata)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (
            workspace_id,
            actor_subject,
            action,
            resource_type,
            resource_id,
            Jsonb(event_metadata or {}),
        ),
    )


def insert_document(
    *,
    document_id: UUID,
    workspace_id: str,
    owner_subject: str,
    actor_subject: str,
    title: str,
    original_filename: str,
    content_sha256: str,
    storage_key: str,
    embedding_model: str,
    chunks: list[str],
    embeddings: list[list[float]],
    byte_size: int = 0,
    workspace_quota_bytes: int = 1073741824,
) -> None:
    _validate_embeddings(chunks, embeddings)
    if byte_size < 0 or workspace_quota_bytes < 1:
        raise ValueError("Document size and workspace quota must be positive")
    if not embedding_model:
        raise ValueError("Embedding model identifier is required")

    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                (workspace_id,),
            )
            cursor.execute(
                """SELECT
                     (SELECT COUNT(*) FROM documents
                      WHERE workspace_id = %s AND byte_size IS NULL)
                     +
                     (SELECT COUNT(*) FROM document_deletion_outbox
                      WHERE workspace_id = %s AND completed_at IS NULL
                        AND byte_size IS NULL),
                     (SELECT COALESCE(SUM(byte_size), 0) FROM documents
                      WHERE workspace_id = %s)
                     +
                     (SELECT COALESCE(SUM(byte_size), 0)
                      FROM document_deletion_outbox
                      WHERE workspace_id = %s AND completed_at IS NULL)""",
                (workspace_id, workspace_id, workspace_id, workspace_id),
            )
            usage_row = cursor.fetchone()
            if usage_row is None:
                raise RuntimeError("Workspace usage query returned no result")
            unverified_count, used_bytes = usage_row
            if unverified_count:
                raise WorkspaceQuotaUnverified(
                    "Existing workspace documents need a storage-size inventory"
                )
            if int(used_bytes) + byte_size > workspace_quota_bytes:
                raise WorkspaceQuotaExceeded(
                    "Workspace document storage quota exceeded"
                )
            cursor.execute(
                """INSERT INTO documents
                (id, workspace_id, owner_subject, title, original_filename,
                 mime_type, content_sha256, storage_key, embedding_model, status,
                 byte_size)
                VALUES (%s, %s, %s, %s, %s, 'application/pdf',
                        %s, %s, %s, 'indexed', %s)""",
                (
                    document_id,
                    workspace_id,
                    owner_subject,
                    title,
                    original_filename,
                    content_sha256,
                    storage_key,
                    embedding_model,
                    byte_size,
                ),
            )
            _insert_chunks(cursor, document_id, workspace_id, chunks, embeddings)
            _insert_audit_event(
                cursor,
                workspace_id=workspace_id,
                actor_subject=actor_subject,
                action="document.upload",
                resource_type="document",
                resource_id=str(document_id),
                event_metadata={"chunks": len(chunks)},
            )


def check_upload_rate_limit(*, workspace_id: str, subject: str, limit: int = 5) -> None:
    if limit < 1:
        raise ValueError("Upload rate limit must be positive")
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """DELETE FROM document_ingestion_rate_limits
                   WHERE window_start < NOW() - INTERVAL '1 day'"""
            )
            cursor.execute(
                """INSERT INTO document_ingestion_rate_limits
                   (workspace_id, subject, window_start, request_count)
                   VALUES (%s, %s, date_trunc('minute', NOW()), 1)
                   ON CONFLICT (workspace_id, subject, window_start)
                   DO UPDATE SET request_count =
                       document_ingestion_rate_limits.request_count + 1
                   WHERE document_ingestion_rate_limits.request_count < %s
                   RETURNING request_count""",
                (workspace_id, subject, limit),
            )
            if cursor.fetchone() is None:
                raise UploadRateLimitExceeded(
                    "Upload rate limit exceeded; retry after the current minute"
                )


def document_exists(*, workspace_id: str, document_id: UUID) -> bool:
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT 1 FROM documents WHERE id = %s AND workspace_id = %s",
                (document_id, workspace_id),
            )
            return cursor.fetchone() is not None


def has_document_permission(
    *, workspace_id: str, document_id: UUID, subject: str, permission: str
) -> bool:
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT 1 FROM documents d
                   WHERE d.id = %s AND d.workspace_id = %s
                     AND (d.owner_subject = %s OR EXISTS (
                         SELECT 1 FROM document_acl a
                         WHERE a.document_id = d.id AND a.subject = %s
                           AND (a.permission = %s OR a.permission = 'write')
                     ))""",
                (document_id, workspace_id, subject, subject, permission),
            )
            return cursor.fetchone() is not None


def grant_document_access(
    *,
    workspace_id: str,
    document_id: UUID,
    actor_subject: str,
    is_admin: bool,
    subject: str,
    permission: str,
    granted_by: str,
) -> bool:
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO document_acl
                   (document_id, subject, permission, granted_by)
                   SELECT id, %s, %s, %s FROM documents
                   WHERE id = %s AND workspace_id = %s
                     AND (owner_subject = %s OR %s)
                   ON CONFLICT (document_id, subject) DO UPDATE
                   SET permission = EXCLUDED.permission,
                       granted_by = EXCLUDED.granted_by
                   RETURNING document_id""",
                (
                    subject,
                    permission,
                    granted_by,
                    document_id,
                    workspace_id,
                    actor_subject,
                    is_admin,
                ),
            )
            granted = cursor.fetchone() is not None
            if granted:
                _insert_audit_event(
                    cursor,
                    workspace_id=workspace_id,
                    actor_subject=actor_subject,
                    action="document.acl.grant",
                    resource_type="document",
                    resource_id=str(document_id),
                    event_metadata={"subject": subject, "permission": permission},
                )
            return granted


def revoke_document_access(
    *,
    workspace_id: str,
    document_id: UUID,
    actor_subject: str,
    is_admin: bool,
    subject: str,
) -> bool:
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """DELETE FROM document_acl a USING documents d
                   WHERE a.document_id = d.id AND d.id = %s AND d.workspace_id = %s
                     AND a.subject = %s
                     AND (d.owner_subject = %s OR %s)
                   RETURNING a.subject""",
                (document_id, workspace_id, subject, actor_subject, is_admin),
            )
            revoked = cursor.fetchone() is not None
            if revoked:
                _insert_audit_event(
                    cursor,
                    workspace_id=workspace_id,
                    actor_subject=actor_subject,
                    action="document.acl.revoke",
                    resource_type="document",
                    resource_id=str(document_id),
                    event_metadata={"subject": subject},
                )
            return revoked


def reindex_document(
    *,
    document_id: UUID,
    workspace_id: str,
    subject: str,
    actor_subject: str,
    is_admin: bool,
    embedding_model: str,
    chunks: list[str],
    embeddings: list[list[float]],
) -> bool:
    _validate_embeddings(chunks, embeddings)
    if not embedding_model:
        raise ValueError("Embedding model identifier is required")

    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """UPDATE documents d SET embedding_model = %s
                   WHERE d.id = %s AND d.workspace_id = %s
                     AND (%s OR d.owner_subject = %s OR EXISTS (
                         SELECT 1 FROM document_acl a
                         WHERE a.document_id = d.id AND a.subject = %s
                           AND a.permission = 'write'
                     )) RETURNING d.id""",
                (
                    embedding_model,
                    document_id,
                    workspace_id,
                    is_admin,
                    subject,
                    subject,
                ),
            )
            if cursor.fetchone() is None:
                return False
            cursor.execute(
                "DELETE FROM document_chunks WHERE document_id = %s",
                (document_id,),
            )
            _insert_chunks(cursor, document_id, workspace_id, chunks, embeddings)
            _insert_audit_event(
                cursor,
                workspace_id=workspace_id,
                actor_subject=actor_subject,
                action="document.reindex",
                resource_type="document",
                resource_id=str(document_id),
                event_metadata={
                    "chunks": len(chunks),
                    "embedding_model": embedding_model,
                },
            )
    return True


def search_chunks(
    *,
    workspace_id: str,
    subject: str,
    is_admin: bool,
    embedding_model: str,
    embedding: list[float],
    limit: int,
) -> list[dict[str, object]]:
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT c.id, c.document_id, d.title, d.original_filename,
                          c.chunk_index, c.content, (c.embedding <=> %s) AS distance
                   FROM document_chunks AS c
                   JOIN documents AS d ON d.id = c.document_id
                   WHERE c.workspace_id = %s AND d.workspace_id = %s
                     AND d.embedding_model = %s
                     AND (%s OR d.owner_subject = %s OR EXISTS (
                         SELECT 1 FROM document_acl a
                         WHERE a.document_id = d.id AND a.subject = %s
                     ))
                   ORDER BY c.embedding <=> %s
                   LIMIT %s""",
                (
                    Vector(embedding),
                    workspace_id,
                    workspace_id,
                    embedding_model,
                    is_admin,
                    subject,
                    subject,
                    Vector(embedding),
                    limit,
                ),
            )
            rows = cursor.fetchall()
    return [
        {
            "chunk_id": str(row[0]),
            "document_id": str(row[1]),
            "title": row[2],
            "filename": row[3],
            "chunk_index": row[4],
            "snippet": row[5],
            "similarity": round(1 - float(row[6]), 6),
        }
        for row in rows
    ]


def remove_document(
    *,
    workspace_id: str,
    document_id: UUID,
    subject: str,
    actor_subject: str,
    is_admin: bool,
) -> str | None:
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """DELETE FROM documents d
                   WHERE d.id = %s AND d.workspace_id = %s
                     AND (%s OR d.owner_subject = %s OR EXISTS (
                         SELECT 1 FROM document_acl a
                         WHERE a.document_id = d.id AND a.subject = %s
                           AND a.permission = 'write'
                     ))
                   RETURNING d.storage_key, d.byte_size""",
                (document_id, workspace_id, is_admin, subject, subject),
            )
            row = cursor.fetchone()
            if row is not None:
                storage_key = str(row[0])
                cursor.execute(
                    """INSERT INTO document_deletion_outbox
                       (document_id, workspace_id, actor_subject, storage_key,
                        byte_size)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (document_id, workspace_id, actor_subject, storage_key, row[1]),
                )
                _insert_audit_event(
                    cursor,
                    workspace_id=workspace_id,
                    actor_subject=actor_subject,
                    action="document.delete",
                    resource_type="document",
                    resource_id=str(document_id),
                )
    return str(row[0]) if row else None


def claim_document_deletions(
    *, batch_size: int = 10, lease_seconds: int = 60
) -> list[tuple[UUID, str, int]]:
    if batch_size < 1 or lease_seconds < 1:
        raise ValueError("Batch size and lease duration must be positive")
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """WITH candidates AS (
                       SELECT id FROM document_deletion_outbox
                       WHERE completed_at IS NULL AND failed_at IS NULL
                         AND available_at <= NOW()
                         AND (locked_until IS NULL OR locked_until < NOW())
                       ORDER BY created_at
                       FOR UPDATE SKIP LOCKED
                       LIMIT %s
                   )
                   UPDATE document_deletion_outbox AS jobs
                   SET locked_until = NOW() + (%s * INTERVAL '1 second'),
                       attempts = jobs.attempts + 1
                   FROM candidates
                   WHERE jobs.id = candidates.id
                   RETURNING jobs.id, jobs.storage_key, jobs.attempts""",
                (batch_size, lease_seconds),
            )
            rows = cursor.fetchall()
    return [(row[0], str(row[1]), int(row[2])) for row in rows]


def complete_document_deletion(*, job_id: UUID) -> None:
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """UPDATE document_deletion_outbox
                   SET completed_at = NOW(), locked_until = NULL, last_error = NULL
                   WHERE id = %s AND completed_at IS NULL AND failed_at IS NULL""",
                (job_id,),
            )


def retry_document_deletion(*, job_id: UUID, error: str, delay_seconds: int) -> None:
    if delay_seconds < 1:
        raise ValueError("Retry delay must be positive")
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """UPDATE document_deletion_outbox
                   SET available_at = NOW() + (%s * INTERVAL '1 second'),
                       locked_until = NULL, last_error = %s
                   WHERE id = %s AND completed_at IS NULL AND failed_at IS NULL""",
                (delay_seconds, error[:500], job_id),
            )


def fail_document_deletion(*, job_id: UUID, error: str) -> None:
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """UPDATE document_deletion_outbox
                   SET failed_at = NOW(), locked_until = NULL, last_error = %s
                   WHERE id = %s AND completed_at IS NULL AND failed_at IS NULL""",
                (error[:500], job_id),
            )


def check_database() -> bool:
    """Check PostgreSQL connectivity and the required pgvector extension."""
    with psycopg.connect(settings.database_url, connect_timeout=5) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')"
            )
            row = cursor.fetchone()
    return bool(row and row[0])


def append_audit_event(
    *,
    workspace_id: str,
    actor_subject: str,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    event_metadata: dict[str, object] | None = None,
) -> None:
    """Append a security event without storing document contents or secrets."""
    with psycopg.connect(settings.database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO audit_events
                   (workspace_id, actor_subject, action, resource_type,
                    resource_id, event_metadata)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (
                    workspace_id,
                    actor_subject,
                    action,
                    resource_type,
                    resource_id,
                    Jsonb(event_metadata or {}),
                ),
            )
