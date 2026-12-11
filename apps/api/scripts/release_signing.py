#!/usr/bin/env python3
"""Sign or authenticate an AirGap AI release manifest with Cosign.

Keep the signature outside the bundle so it does not alter the signed inventory.
Distribute the public key through a separate trusted channel.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

try:
    from scripts.release_bundle import BundleError, verify_manifest
except ModuleNotFoundError:
    from release_bundle import BundleError, verify_manifest

MANIFEST_NAME = "release-manifest.json"


class SigningError(RuntimeError):
    """Raised when release signing or verification fails."""


def _cosign(command: list[str]) -> None:
    if shutil.which("cosign") is None:
        raise SigningError(
            "Cosign is required. Install a pinned, verified Cosign release."
        )
    try:
        subprocess.run(command, check=True, text=True)
    except subprocess.CalledProcessError as exc:
        raise SigningError(
            f"Cosign command failed with exit code {exc.returncode}."
        ) from exc


def sign_release(bundle: Path, key: Path, signature: Path) -> None:
    manifest = bundle.resolve() / MANIFEST_NAME
    key = key.resolve()
    signature = signature.absolute()
    if not manifest.is_file():
        raise SigningError(f"Release manifest not found: {manifest}")
    if not key.is_file():
        raise SigningError(f"Private signing key not found: {key}")
    if signature.exists():
        raise SigningError(f"Refusing to overwrite signature: {signature}")
    if signature.is_relative_to(bundle.resolve()):
        raise SigningError("Keep the signature outside the release bundle.")
    try:
        verify_manifest(bundle)
    except (BundleError, OSError) as exc:
        raise SigningError(f"Refusing to sign an invalid bundle: {exc}") from exc
    signature.parent.mkdir(parents=True, exist_ok=True)
    _cosign(
        [
            "cosign",
            "sign-blob",
            "--key",
            str(key),
            "--output-signature",
            str(signature),
            str(manifest),
        ]
    )


def verify_release(bundle: Path, public_key: Path, signature: Path) -> None:
    manifest = bundle.resolve() / MANIFEST_NAME
    public_key = public_key.resolve()
    signature = signature.absolute()
    if not manifest.is_file():
        raise SigningError(f"Release manifest not found: {manifest}")
    if not public_key.is_file():
        raise SigningError(f"Public verification key not found: {public_key}")
    if not signature.is_file():
        raise SigningError(f"Release signature not found: {signature}")
    if signature.is_relative_to(bundle.resolve()):
        raise SigningError("The detached signature must be stored outside the bundle.")
    _cosign(
        [
            "cosign",
            "verify-blob",
            "--key",
            str(public_key),
            "--signature",
            str(signature),
            str(manifest),
        ]
    )
    try:
        verify_manifest(bundle)
    except (BundleError, OSError) as exc:
        raise SigningError(
            f"Signed bundle inventory verification failed: {exc}"
        ) from exc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    sign = commands.add_parser("sign", help="Sign a verified release manifest.")
    sign.add_argument("--bundle", type=Path, required=True)
    sign.add_argument("--key", type=Path, required=True)
    sign.add_argument("--signature", type=Path, required=True)
    verify = commands.add_parser(
        "verify", help="Verify signature and bundle inventory."
    )
    verify.add_argument("--bundle", type=Path, required=True)
    verify.add_argument("--public-key", type=Path, required=True)
    verify.add_argument("--signature", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "sign":
            sign_release(args.bundle, args.key, args.signature)
            print(f"Signed release manifest: {args.signature}")
        else:
            verify_release(args.bundle, args.public_key, args.signature)
            print("Release signature and SHA-256 inventory verified.")
    except (SigningError, BundleError, OSError) as exc:
        print(f"Release signing failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
