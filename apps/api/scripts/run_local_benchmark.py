"""Run a repeatable local NYA benchmark with Docker resource sampling.

Run from apps/api after the synthetic corpus is indexed and the API is ready.
AIRGAP_API_URL and AIRGAP_DEMO_READER_TOKEN must be set in the environment.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


def run_command(command: list[str], *, cwd: Path, timeout: int = 20) -> str:
    try:
        result = subprocess.run(
            command, cwd=cwd, capture_output=True, text=True, timeout=timeout
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"unavailable: {type(exc).__name__}: {exc}"
    output = (result.stdout + result.stderr).strip()
    return output if result.returncode == 0 else f"exit={result.returncode}\n{output}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument(
        "--output-dir", type=Path, default=Path("../../benchmark-results")
    )
    parser.add_argument(
        "--dataset", type=Path, default=Path("evals/industry_qa.json")
    )
    parser.add_argument("--sample-interval-seconds", type=float, default=2.0)
    parser.add_argument("--skip-warmup", action="store_true")
    parser.add_argument("--docker-command", default="docker")
    args = parser.parse_args()

    if args.runs < 1:
        parser.error("--runs must be at least 1")
    if args.sample_interval_seconds <= 0:
        parser.error("--sample-interval-seconds must be greater than zero")
    if not os.getenv("AIRGAP_API_URL", "").strip():
        parser.error("AIRGAP_API_URL is required")
    if not os.getenv("AIRGAP_DEMO_READER_TOKEN", "").strip():
        parser.error("AIRGAP_DEMO_READER_TOKEN is required")
    if not args.dataset.is_file():
        parser.error(f"Dataset does not exist: {args.dataset}")

    started = datetime.now(UTC)
    run_id = started.strftime("%Y%m%dT%H%M%SZ")
    output_dir = args.output_dir / f"nya-m5-{run_id}"
    output_dir.mkdir(parents=True, exist_ok=False)
    repo_root = Path.cwd().resolve().parents[1]

    host_info = {
        "started_at_utc": started.isoformat(),
        "git_commit": run_command(["git", "rev-parse", "HEAD"], cwd=repo_root),
        "git_worktree": run_command(["git", "status", "--short"], cwd=repo_root),
        "host": run_command(["uname", "-a"], cwd=repo_root),
        "docker_version": run_command(
            [args.docker_command, "version"], cwd=repo_root
        ),
        "compose_version": run_command(
            [args.docker_command, "compose", "version"], cwd=repo_root
        ),
        "compose_images": run_command(
            [args.docker_command, "compose", "config", "--images"], cwd=repo_root
        ),
        "compose_services": run_command(
            [args.docker_command, "compose", "ps"], cwd=repo_root
        ),
        "api_host": urlsplit(os.environ["AIRGAP_API_URL"]).hostname or "not-reported",
        "chat_model": os.getenv("OLLAMA_CHAT_MODEL", "not-reported"),
        "embedding_model": os.getenv("OLLAMA_EMBEDDING_MODEL", "not-reported"),
        "dataset": str(args.dataset),
    }
    (output_dir / "host-info.json").write_text(
        json.dumps(host_info, indent=2) + "\n", encoding="utf-8"
    )

    sampler_log = (output_dir / "container-sampler.log").open("w", encoding="utf-8")
    sampler = subprocess.Popen(
        [
            sys.executable,
            "scripts/sample_container_resources.py",
            "--output",
            str((output_dir / "container-stats.csv").resolve()),
            "--duration-seconds",
            "86400",
            "--interval-seconds",
            str(args.sample_interval_seconds),
            "--docker-command",
            args.docker_command,
        ],
        cwd=Path.cwd(),
        stdout=sampler_log,
        stderr=subprocess.STDOUT,
        text=True,
    )
    time.sleep(1)
    if sampler.poll() is not None:
        sampler_log.close()
        log_path = output_dir / "container-sampler.log"
        print(
            f"Container sampler exited early. See {log_path}",
            file=sys.stderr,
        )
        return 2

    evaluator = Path("scripts/evaluate_industry_demo.py")
    exit_codes: dict[str, int] = {}
    try:
        if not args.skip_warmup:
            warmup = subprocess.run(
                [
                    sys.executable,
                    str(evaluator),
                    "--dataset",
                    str(args.dataset),
                    "--output",
                    str((output_dir / "warmup.json").resolve()),
                ],
                check=False,
            )
            exit_codes["warmup"] = warmup.returncode

        for index in range(1, args.runs + 1):
            stem = f"run-{index}"
            result = subprocess.run(
                [
                    sys.executable,
                    str(evaluator),
                    "--dataset",
                    str(args.dataset),
                    "--output",
                    str((output_dir / f"{stem}.json").resolve()),
                    "--csv-output",
                    str((output_dir / f"{stem}-cases.csv").resolve()),
                ],
                check=False,
            )
            exit_codes[stem] = result.returncode
    finally:
        if sampler.poll() is None:
            sampler.send_signal(signal.SIGINT)
            try:
                sampler.wait(timeout=10)
            except subprocess.TimeoutExpired:
                sampler.kill()
                sampler.wait()
        sampler_log.close()

    manifest: dict[str, Any] = {
        "run_id": run_id,
        "started_at_utc": started.isoformat(),
        "finished_at_utc": datetime.now(UTC).isoformat(),
        "measured_runs": args.runs,
        "warmup_included": not args.skip_warmup,
        "exit_codes": exit_codes,
        "container_sampler_exit_code": sampler.returncode,
        "artifacts": sorted(path.name for path in output_dir.iterdir()),
        "interpretation": (
            "Evaluation exit code 0 means configured metric gates passed. "
            "Human claim-level citation review and restart/recovery checks remain "
            "manual. Container stats are host-observed Docker samples."
        ),
    }
    (output_dir / "run-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Benchmark artifacts: {output_dir}")
    print(json.dumps(manifest, indent=2))
    evaluations_passed = all(code == 0 for code in exit_codes.values())
    return 0 if evaluations_passed and sampler.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
