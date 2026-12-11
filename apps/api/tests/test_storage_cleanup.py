from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.documents import cleanup_worker, storage


def test_delete_document_is_idempotent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        storage, "settings", SimpleNamespace(document_storage_path=str(tmp_path))
    )
    document_id = uuid4()
    path = tmp_path / f"{document_id}.pdf"
    path.write_bytes(b"synthetic PDF bytes")

    storage.delete_document(path.name)
    storage.delete_document(path.name)

    assert not path.exists()


def test_delete_document_rejects_noncanonical_storage_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        storage, "settings", SimpleNamespace(document_storage_path=str(tmp_path))
    )
    outside = tmp_path.parent / "outside.pdf"
    outside.write_bytes(b"must remain")

    with pytest.raises(ValueError, match="Invalid document storage key"):
        storage.delete_document("../outside.pdf")

    assert outside.read_bytes() == b"must remain"


def test_delete_document_unlinks_symlink_without_following_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        storage, "settings", SimpleNamespace(document_storage_path=str(tmp_path))
    )
    outside = tmp_path.parent / "outside-target.pdf"
    outside.write_bytes(b"must remain")
    link = tmp_path / f"{uuid4()}.pdf"
    link.symlink_to(outside)

    storage.delete_document(link.name)

    assert not link.exists()
    assert outside.read_bytes() == b"must remain"


def test_worker_retries_transient_errors_and_dead_letters_invalid_keys(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transient_id = uuid4()
    invalid_id = uuid4()
    jobs = [
        (transient_id, f"{uuid4()}.pdf", 1),
        (invalid_id, "../outside.pdf", 1),
    ]
    retries: list[dict[str, object]] = []
    failures: list[dict[str, object]] = []

    monkeypatch.setattr(
        cleanup_worker.repository, "claim_document_deletions", lambda **_: jobs
    )
    monkeypatch.setattr(
        cleanup_worker.storage,
        "delete_document",
        lambda key: (_ for _ in ()).throw(
            ValueError("Invalid document storage key")
            if key.startswith("../")
            else OSError("synthetic filesystem failure")
        ),
    )
    monkeypatch.setattr(
        cleanup_worker.repository,
        "retry_document_deletion",
        lambda **kwargs: retries.append(kwargs),
    )
    monkeypatch.setattr(
        cleanup_worker.repository,
        "fail_document_deletion",
        lambda **kwargs: failures.append(kwargs),
    )
    monkeypatch.setattr(
        cleanup_worker.repository,
        "complete_document_deletion",
        lambda **_: pytest.fail("failed jobs must not be acknowledged"),
    )

    completed, failed = cleanup_worker.process_deletion_batch()

    assert (completed, failed) == (0, 2)
    assert retries == [
        {
            "job_id": transient_id,
            "error": "OSError: synthetic filesystem failure",
            "delay_seconds": 2,
        }
    ]
    assert failures == [
        {
            "job_id": invalid_id,
            "error": "ValueError: Invalid document storage key",
        }
    ]
