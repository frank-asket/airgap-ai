#!/usr/bin/env python3
"""Build and assemble a Docker-image release for disconnected installation.

Run from the repository root. The caller supplies a non-secret Compose env file.
The env file is read by Compose but is never copied into the release bundle.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

try:
    from scripts.release_bundle import BundleError, create_manifest
except ModuleNotFoundError:
    from release_bundle import BundleError, create_manifest

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
RELEASE_FILES = (
    "docker-compose.yml",
    ".env.example",
    "docs/deployment/OFFLINE_DEPLOYMENT.md",
)


class PackagingError(RuntimeError):
    """Raised when release packaging cannot be completed safely."""


def _run(command: list[str], *, capture: bool = False) -> str:
    try:
        result = subprocess.run(
            command,
            cwd=REPOSITORY_ROOT,
            check=True,
            text=True,
            capture_output=capture,
        )
    except FileNotFoundError as exc:
        raise PackagingError(f"Required executable not found: {command[0]}") from exc
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.strip() if exc.stderr else str(exc)
        raise PackagingError(f"Command failed: {' '.join(command)}: {detail}") from exc
    return result.stdout.strip() if capture else ""


def _copy_release_inputs(destination: Path) -> None:
    for relative in RELEASE_FILES:
        source = REPOSITORY_ROOT / relative
        if not source.is_file():
            raise PackagingError(f"Required release input is missing: {relative}")
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)

    tools = destination / "tools"
    tools.mkdir(parents=True, exist_ok=True)
    for tool_name in ("release_bundle.py", "release_signing.py"):
        shutil.copy2(
            REPOSITORY_ROOT / "apps/api/scripts" / tool_name,
            tools / tool_name,
        )

    for relative in ("infra/postgres/init", "infra/keycloak"):
        source = REPOSITORY_ROOT / relative
        if not source.is_dir():
            raise PackagingError(f"Required release directory is missing: {relative}")
        target = destination / relative
        shutil.copytree(source, target, symlinks=False)


def _copy_models(source: Path | None, destination: Path) -> None:
    if source is None:
        return
    if source.is_symlink():
        raise PackagingError("Model directory must not be a symlink.")
    source = source.resolve()
    if not source.is_dir():
        raise PackagingError(f"Model directory does not exist: {source}")
    if any(path.is_symlink() for path in source.rglob("*")):
        raise PackagingError("Model directories must not contain symlinks.")
    target = destination / "models"
    if target.exists():
        raise PackagingError("The release bundle already contains a models directory.")
    shutil.copytree(source, target, symlinks=False)


def package_release(
    *,
    env_file: Path,
    output: Path,
    version: str,
    models_dir: Path | None = None,
) -> Path:
    env_file = env_file.resolve()
    if not env_file.is_file():
        raise PackagingError(f"Compose env file does not exist: {env_file}")
    output = output.resolve()
    if output == REPOSITORY_ROOT or REPOSITORY_ROOT in output.parents:
        raise PackagingError("Output must be outside the source repository.")
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise PackagingError("Output directory must be empty.")

    compose = [
        "docker",
        "compose",
        "--project-name",
        "airgap-ai",
        "--env-file",
        str(env_file),
        "--profile",
        "*",
    ]
    _run([*compose, "build", "--pull"])
    _run([*compose, "pull", "--ignore-buildable"])

    image_output = _run([*compose, "config", "--images"], capture=True)
    images = sorted(
        {line.strip() for line in image_output.splitlines() if line.strip()}
    )
    if not images:
        raise PackagingError("Compose did not resolve any service images.")

    inspect_output = _run(
        ["docker", "image", "inspect", *images],
        capture=True,
    )
    try:
        inspected: list[dict[str, Any]] = json.loads(inspect_output)
    except json.JSONDecodeError as exc:
        raise PackagingError("Docker returned invalid image inspection data.") from exc
    if len(inspected) != len(images):
        raise PackagingError("Not every resolved Compose image was inspected.")

    output.mkdir(parents=True, exist_ok=True)
    _copy_release_inputs(output)
    _copy_models(models_dir, output)
    (output / "images").mkdir()
    _run(
        [
            "docker",
            "image",
            "save",
            "-o",
            str(output / "images" / "images.tar"),
            *images,
        ]
    )

    image_records = []
    for image in inspected:
        image_records.append(
            {
                "id": image.get("Id"),
                "tags": sorted(image.get("RepoTags") or []),
                "repo_digests": sorted(image.get("RepoDigests") or []),
            }
        )
    metadata = {
        "bundle_version": version,
        "images": sorted(image_records, key=lambda item: item.get("id") or ""),
        "models_included": models_dir is not None,
        "model_directory": "models" if models_dir is not None else None,
        "notes": [
            "Image digests identify the images packaged by this build.",
            "A SHA-256 manifest is not a publisher signature.",
            "The supplied Compose env file is intentionally not copied.",
            "Model provenance and license review remain the operator's responsibility.",
        ],
    }
    (output / "release-metadata.json").write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    try:
        return create_manifest(output, version)
    except (BundleError, OSError) as exc:
        raise PackagingError(f"Could not create release manifest: {exc}") from exc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument(
        "--models-dir",
        type=Path,
        help="Optional pre-staged Ollama model directory; never downloads models.",
    )
    args = parser.parse_args()
    try:
        manifest = package_release(
            env_file=args.env_file,
            output=args.output,
            version=args.version,
            models_dir=args.models_dir,
        )
    except (PackagingError, BundleError, OSError) as exc:
        print(f"Offline packaging failed: {exc}", file=sys.stderr)
        return 1
    print(f"Created offline release manifest: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
