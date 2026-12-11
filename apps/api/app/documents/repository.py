import math
from typing import Any
from uuid import UUID

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector

from app.config import settings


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
    for index, (content, embedding) in enumerate(
        zip(chunks, embeddings, strict=True)
    ):
        cursor.execute(
            """INSERT INTO document_chunks
            (id, document_id, workspace_id, chunk_index, content, embedding)
            VALUES (gen_random_uuid(), %s, %s, %s, %s, %s)""",
            (document_id, workspace_id, index, content, Vector(embedding)),
        )


def insert_document(
    *,
    document_id: UUID,
    workspace_id: str,
    title: str,
    original_filename: str,
    content_sha256: str,
    storage_key: str,
    embedding_model: str,
    chunks: list[str],
    embeddings: list[list[float]],
) -> None:
    _validate_embeddings(chunks, embeddings)
    if not embedding_model:
        raise ValueError("Embedding model identifier is required")

    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO documents
                (id, workspace_id, title, original_filename, mime_type,
                 content_sha256, storage_key, embedding_model, status)
                VALUES (%s, %s, %s, %s, 'application/pdf', %s, %s, %s, 'indexed')""",
                (
                    document_id,
                    workspace_id,
                    title,
                    original_filename,
                    content_sha256,
                    storage_key,
                    embedding_model,
                ),
            )
            _insert_chunks(cursor, document_id, workspace_id, chunks, embeddings)


def reindex_document(
    *,
    document_id: UUID,
    workspace_id: str,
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
                """UPDATE documents SET embedding_model = %s
                   WHERE id = %s AND workspace_id = %s RETURNING id""",
                (embedding_model, document_id, workspace_id),
            )
            if cursor.fetchone() is None:
                return False
            cursor.execute(
                "DELETE FROM document_chunks WHERE document_id = %s",
                (document_id,),
            )
            _insert_chunks(cursor, document_id, workspace_id, chunks, embeddings)
    return True


def search_chunks(
    *,
    workspace_id: str,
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
                   ORDER BY c.embedding <=> %s
                   LIMIT %s""",
                (
                    Vector(embedding),
                    workspace_id,
                    workspace_id,
                    embedding_model,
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


def remove_document(*, workspace_id: str, document_id: UUID) -> str | None:
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """DELETE FROM documents
                   WHERE id = %s AND workspace_id = %s
                   RETURNING storage_key""",
                (document_id, workspace_id),
            )
            row = cursor.fetchone()
    return str(row[0]) if row else None


def check_database() -> bool:
    """Check PostgreSQL connectivity and the required pgvector extension."""
    with psycopg.connect(settings.database_url, connect_timeout=5) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')"
            )
            row = cursor.fetchone()
    return bool(row and row[0])
