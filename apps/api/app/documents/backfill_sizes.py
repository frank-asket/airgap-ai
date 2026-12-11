from __future__ import annotations

import argparse
import os
import stat
from pathlib import Path
from uuid import UUID

import psycopg

from app.config import settings


def inventory(*, apply: bool) -> int:
    admin_url = os.getenv("DATABASE_ADMIN_URL")
    if not admin_url:
        raise RuntimeError(
            "Set DATABASE_ADMIN_URL explicitly for this operator command"
        )
    root = Path(settings.document_storage_path).resolve()
    updated = 0
    with psycopg.connect(admin_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT 'document' AS kind, id, storage_key FROM documents
                   WHERE byte_size IS NULL
                   UNION ALL
                   SELECT 'outbox' AS kind, id, storage_key
                   FROM document_deletion_outbox
                   WHERE byte_size IS NULL AND completed_at IS NULL
                   ORDER BY kind, id"""
            )
            rows = cursor.fetchall()
            for kind, raw_id, storage_key in rows:
                document_id = UUID(str(raw_id))
                try:
                    file_id = UUID(Path(str(storage_key)).stem)
                except ValueError as exc:
                    raise RuntimeError("Unexpected document storage key") from exc
                expected_key = f"{file_id}.pdf"
                if storage_key != expected_key:
                    raise RuntimeError(f"Unexpected storage key: {storage_key}")
                path = root / expected_key
                try:
                    metadata = path.lstat()
                except FileNotFoundError as exc:
                    if kind == "document":
                        raise RuntimeError(
                            f"Document file is missing for {document_id}"
                        ) from exc
                    size = 0
                else:
                    if not stat.S_ISREG(metadata.st_mode):
                        raise RuntimeError(
                            f"Storage entry is not a regular file: {storage_key}"
                        )
                    size = metadata.st_size
                if apply:
                    table = (
                        "documents"
                        if kind == "document"
                        else "document_deletion_outbox"
                    )
                    cursor.execute(
                        f"""UPDATE {table} SET byte_size = %s
                            WHERE id = %s AND byte_size IS NULL""",
                        (size, document_id),
                    )
                    if cursor.rowcount != 1:
                        raise RuntimeError(
                            f"Concurrent inventory change for {document_id}"
                        )
                updated += 1
    return updated


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inventory legacy document file sizes for workspace quotas."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write the measured sizes. Without this flag, only validate and report.",
    )
    args = parser.parse_args()
    count = inventory(apply=args.apply)
    mode = "Updated" if args.apply else "Validated"
    print(f"{mode} {count} legacy document file sizes.")
    if not args.apply:
        print("Re-run with --apply to persist the inventory.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
