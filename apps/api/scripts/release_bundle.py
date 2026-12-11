#!/usr/bin/env python3
"""Create and verify deterministic SHA-256 manifests for offline release bundles."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

MANIFEST_NAME = "release-manifest.json"
MANIFEST_TEMP_NAME = f".{MANIFEST_NAME}.tmp"
SCHEMA_VERSION = 1
CHUNK_SIZE = 1024 * 1024
VERSION_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,63}$")


class BundleError(ValueError):
    """Raised when a release bundle is unsafe or does not match its manifest."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _inventory(root: Path) -> list[dict[str, Any]]:
    if not root.is_dir():
        raise BundleError(f"Bundle directory does not exist: {root}")
    entries: list[dict[str, Any]] = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise BundleError(f"Symlinks are not permitted in bundles: {path}")
        if not path.is_file() or path.name in {MANIFEST_NAME, MANIFEST_TEMP_NAME}:
            continue
        relative = path.relative_to(root).as_posix()
        entries.append(
            {
                "path": relative,
                "size_bytes": path.stat().st_size,
                "sha256": _sha256(path),
            }
        )
    return entries


def create_manifest(root: Path, version: str) -> Path:
    if not VERSION_PATTERN.fullmatch(version):
        raise BundleError("Version must be 1-64 safe filename characters.")
    root = root.resolve()
    manifest_path = root / MANIFEST_NAME
    payload = {
        "schema_version": SCHEMA_VERSION,
        "bundle_version": version,
        "hash_algorithm": "sha256",
        "files": _inventory(root),
    }
    temporary = root / MANIFEST_TEMP_NAME
    if temporary.is_symlink():
        raise BundleError("Manifest temporary path must not be a symlink.")
    if temporary.exists():
        if not temporary.is_file():
            raise BundleError("Manifest temporary path must be a regular file.")
        temporary.unlink()
    temporary.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(manifest_path)
    return manifest_path


def verify_manifest(root: Path) -> dict[str, Any]:
    root = root.resolve()
    manifest_path = root / MANIFEST_NAME
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise BundleError(f"Missing or unsafe {MANIFEST_NAME}")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BundleError("Manifest is unreadable or invalid JSON.") from exc
    if (
        not isinstance(manifest, dict)
        or manifest.get("schema_version") != SCHEMA_VERSION
        or manifest.get("hash_algorithm") != "sha256"
        or not isinstance(manifest.get("bundle_version"), str)
        or not VERSION_PATTERN.fullmatch(manifest["bundle_version"])
        or not isinstance(manifest.get("files"), list)
    ):
        raise BundleError("Unsupported or malformed release manifest.")

    expected: dict[str, dict[str, Any]] = {}
    for entry in manifest["files"]:
        if not isinstance(entry, dict):
            raise BundleError("Manifest contains a malformed file entry.")
        relative = entry.get("path")
        if not isinstance(relative, str) or not relative:
            raise BundleError("Manifest contains an invalid file path.")
        candidate = Path(relative)
        if candidate.is_absolute() or ".." in candidate.parts or relative in expected:
            raise BundleError(f"Unsafe or duplicate manifest path: {relative}")
        if (
            not isinstance(entry.get("size_bytes"), int)
            or entry["size_bytes"] < 0
            or not isinstance(entry.get("sha256"), str)
            or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])
        ):
            raise BundleError(f"Malformed metadata for bundle file: {relative}")
        expected[relative] = entry

    actual_entries = _inventory(root)
    actual = {entry["path"]: entry for entry in actual_entries}
    if set(actual) != set(expected):
        missing = sorted(set(expected) - set(actual))
        unexpected = sorted(set(actual) - set(expected))
        raise BundleError(
            f"Bundle inventory mismatch; missing={missing}, unexpected={unexpected}"
        )
    for relative, expected_entry in expected.items():
        actual_entry = actual[relative]
        if (
            actual_entry["size_bytes"] != expected_entry["size_bytes"]
            or actual_entry["sha256"] != expected_entry["sha256"]
        ):
            raise BundleError(f"Checksum or size mismatch: {relative}")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create", help="Create a SHA-256 release manifest.")
    create.add_argument("--directory", type=Path, required=True)
    create.add_argument("--version", required=True)
    verify = commands.add_parser(
        "verify", help="Verify manifest and exact file inventory."
    )
    verify.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "create":
            path = create_manifest(args.directory, args.version)
            print(f"Created {path}")
        else:
            manifest = verify_manifest(args.directory)
            print(
                f"Verified bundle {manifest['bundle_version']}: "
                f"{len(manifest['files'])} files"
            )
    except (BundleError, OSError) as exc:
        print(f"Bundle verification failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
