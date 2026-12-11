from __future__ import annotations

from pathlib import Path

import pytest

from scripts import release_signing
from scripts.release_bundle import create_manifest


def test_signing_refuses_invalid_bundle_before_cosign(
    tmp_path: Path, monkeypatch
) -> None:
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    payload = bundle / "payload.txt"
    payload.write_text("original", encoding="utf-8")
    create_manifest(bundle, "test")
    payload.write_text("tampered", encoding="utf-8")
    key = tmp_path / "private.key"
    key.write_text("test-key", encoding="utf-8")
    signature = tmp_path / "detached" / "release.sig"
    calls: list[list[str]] = []
    monkeypatch.setattr(release_signing, "_cosign", calls.append)

    with pytest.raises(release_signing.SigningError, match="invalid bundle"):
        release_signing.sign_release(bundle, key, signature)

    assert calls == []
    assert not signature.exists()


def test_sign_and_verify_use_detached_signature_and_external_key(
    tmp_path: Path, monkeypatch
) -> None:
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "payload.txt").write_text("release", encoding="utf-8")
    create_manifest(bundle, "test")
    private_key = tmp_path / "private.key"
    public_key = tmp_path / "public.key"
    signature = tmp_path / "transfer" / "release.sig"
    private_key.write_text("private", encoding="utf-8")
    public_key.write_text("public", encoding="utf-8")
    calls: list[list[str]] = []
    monkeypatch.setattr(release_signing, "_cosign", calls.append)

    release_signing.sign_release(bundle, private_key, signature)
    signature.parent.mkdir(parents=True, exist_ok=True)
    signature.write_text("detached-signature", encoding="utf-8")
    release_signing.verify_release(bundle, public_key, signature)

    assert len(calls) == 2
    assert calls[0][1] == "sign-blob"
    assert calls[1][1] == "verify-blob"
    assert str(signature) not in calls[0][-1]
    assert str(signature) in calls[1]
    assert str(public_key) in calls[1]


def test_signing_rejects_signature_inside_bundle(tmp_path: Path) -> None:
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "payload.txt").write_text("release", encoding="utf-8")
    create_manifest(bundle, "test")
    key = tmp_path / "private.key"
    key.write_text("private", encoding="utf-8")

    with pytest.raises(release_signing.SigningError, match="outside"):
        release_signing.sign_release(bundle, key, bundle / "release.sig")
