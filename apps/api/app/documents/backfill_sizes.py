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
                """SELECT id, storage_key FROM documents
                   WHERE byte_size IS NULL ORDER BY workspace_id, id FOR UPDATE"""
            )
            rows = cursor.fetchall()
            for raw_id, storage_key in rows:
                document_id = UUID(str(raw_id))
                expected_key = f"{document_id}.pdf"
                if storage_key != expected_key:
                    raise RuntimeError(
                        f"Unexpected storage key for document {document_id}"
                    )
                path = root / expected_key
                metadata = path.lstat()
                if not stat.S_ISREG(metadata.st_mode):
                    raise RuntimeError(f"Document {document_id} is not a regular file")
                if apply:
                    cursor.execute(
                        """UPDATE documents SET byte_size = %s
                           WHERE id = %s AND byte_size IS NULL""",
                        (metadata.st_size, document_id),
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
