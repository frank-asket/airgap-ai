from pathlib import Path

import pytest

from scripts.release_bundle import (
    BundleError,
    create_manifest,
    verify_manifest,
)


def test_manifest_round_trip_and_nested_files(tmp_path: Path) -> None:
    (tmp_path / "images").mkdir()
    (tmp_path / "images" / "api.tar").write_bytes(b"container-image")
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "model.gguf").write_bytes(b"local-model")

    create_manifest(tmp_path, "1.2.3")

    manifest = verify_manifest(tmp_path)
    assert manifest["bundle_version"] == "1.2.3"
    assert [item["path"] for item in manifest["files"]] == [
        "images/api.tar",
        "models/model.gguf",
    ]


def test_verification_detects_modified_file(tmp_path: Path) -> None:
    artifact = tmp_path / "api.tar"
    artifact.write_bytes(b"original")
    create_manifest(tmp_path, "test-build")
    artifact.write_bytes(b"modified")

    with pytest.raises(BundleError, match="Checksum or size mismatch"):
        verify_manifest(tmp_path)


def test_verification_detects_unmanifested_file(tmp_path: Path) -> None:
    (tmp_path / "api.tar").write_bytes(b"image")
    create_manifest(tmp_path, "test-build")
    (tmp_path / "unexpected.txt").write_text("extra", encoding="utf-8")

    with pytest.raises(BundleError, match="inventory mismatch"):
        verify_manifest(tmp_path)


def test_creation_rejects_symlinks(tmp_path: Path) -> None:
    target = tmp_path / "target.txt"
    target.write_text("content", encoding="utf-8")
    (tmp_path / "linked.txt").symlink_to(target)

    with pytest.raises(BundleError, match="Symlinks"):
        create_manifest(tmp_path, "test-build")


def test_creation_rejects_unsafe_version(tmp_path: Path) -> None:
    with pytest.raises(BundleError, match="Version"):
        create_manifest(tmp_path, "../outside")


def test_creation_recovers_from_interrupted_manifest_write(tmp_path: Path) -> None:
    (tmp_path / "api.tar").write_bytes(b"image")
    temporary = tmp_path / ".release-manifest.json.tmp"
    temporary.write_text("partial", encoding="utf-8")

    create_manifest(tmp_path, "recovered")

    assert not temporary.exists()
    assert verify_manifest(tmp_path)["bundle_version"] == "recovered"
