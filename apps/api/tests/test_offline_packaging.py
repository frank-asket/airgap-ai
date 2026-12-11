from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import package_offline_release as packaging


def test_copy_models_preserves_files(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "manifest.json").write_text('{"model":"local"}', encoding="utf-8")
    destination = tmp_path / "bundle"
    destination.mkdir()

    packaging._copy_models(source, destination)

    assert (destination / "models" / "manifest.json").read_text() == (
        '{"model":"local"}'
    )


def test_copy_models_rejects_symlinks(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    outside = tmp_path / "outside.bin"
    outside.write_bytes(b"private")
    (source / "linked.bin").symlink_to(outside)
    destination = tmp_path / "bundle"
    destination.mkdir()

    with pytest.raises(packaging.PackagingError, match="symlinks"):
        packaging._copy_models(source, destination)


def test_release_inputs_never_copy_operator_env_file(
    tmp_path: Path, monkeypatch
) -> None:
    root = tmp_path / "repo"
    (root / "docs/deployment").mkdir(parents=True)
    (root / "infra/postgres/init").mkdir(parents=True)
    (root / "infra/keycloak").mkdir(parents=True)
    (root / "apps/api/scripts").mkdir(parents=True)
    (root / "docker-compose.yml").write_text("services: {}\n")
    (root / ".env.example").write_text("SAFE_TEMPLATE=1\n")
    (root / "docs/deployment/OFFLINE_DEPLOYMENT.md").write_text("# Offline\n")
    (root / "infra/postgres/init/001.sql").write_text("SELECT 1;\n")
    (root / "infra/keycloak/realm.json").write_text("{}\n")
    (root / "apps/api/scripts/release_bundle.py").write_text("# verifier\\n")
    (root / "apps/api/scripts/release_signing.py").write_text("# signer\\n")
    operator_env = root / ".env"
    operator_env.write_text("POSTGRES_PASSWORD=do-not-package\n")
    destination = tmp_path / "bundle"

    monkeypatch.setattr(packaging, "REPOSITORY_ROOT", root)
    destination.mkdir()
    packaging._copy_release_inputs(destination)

    assert not (destination / ".env").exists()
    assert (destination / ".env.example").is_file()
    assert "do-not-package" not in json.dumps(
        [path.read_text() for path in destination.rglob("*") if path.is_file()]
    )
