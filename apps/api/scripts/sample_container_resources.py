"""Sample Docker container resource usage to a timestamped CSV file.

Run from the repository root while a benchmark is in progress. This records
host-observed container statistics; it does not measure host-wide utilization.
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

FIELDS = [
    "timestamp_utc",
    "container_name",
    "container_id",
    "cpu_percent",
    "memory_usage",
    "memory_percent",
    "network_io",
    "block_io",
    "pids",
]


def parse_stats_line(line: str, timestamp: str) -> dict[str, str]:
    """Convert one Docker --format '{{json .}}' row into stable CSV columns."""
    payload: Any = json.loads(line)
    if not isinstance(payload, dict):
        raise ValueError("Docker stats row must be a JSON object")

    def field(*names: str) -> str:
        for name in names:
            value = payload.get(name)
            if value is not None:
                return str(value)
        return ""

    name = field("Name", "name")
    container_id = field("ID", "Id", "id")
    if not name and not container_id:
        raise ValueError("Docker stats row has no container name or ID")

    return {
        "timestamp_utc": timestamp,
        "container_name": name,
        "container_id": container_id,
        "cpu_percent": field("CPUPerc", "cpu_percent"),
        "memory_usage": field("MemUsage", "memory_usage"),
        "memory_percent": field("MemPerc", "memory_percent"),
        "network_io": field("NetIO", "net_io"),
        "block_io": field("BlockIO", "block_io"),
        "pids": field("PIDs", "pids"),
    }


def collect_sample(docker_command: str) -> list[dict[str, str]]:
    """Collect one point-in-time sample for all running containers."""
    completed = subprocess.run(
        [
            docker_command,
            "stats",
            "--no-stream",
            "--format",
            "{{json .}}",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    timestamp = datetime.now(UTC).isoformat(timespec="seconds")
    rows = [
        parse_stats_line(line, timestamp)
        for line in completed.stdout.splitlines()
        if line.strip()
    ]
    return rows


def sample(
    output: Path,
    duration_seconds: int,
    interval_seconds: float,
    docker_command: str = "docker",
) -> int:
    """Sample until the requested duration elapses; return sample count."""
    output.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + duration_seconds
    count = 0
    with output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        try:
            while True:
                rows = collect_sample(docker_command)
                writer.writerows(rows)
                stream.flush()
                count += 1
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                time.sleep(min(interval_seconds, remaining))
        except KeyboardInterrupt:
            # A parent benchmark runner may stop sampling after its final run.
            pass
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("container-stats.csv"))
    parser.add_argument("--duration-seconds", type=int, default=600)
    parser.add_argument("--interval-seconds", type=float, default=2.0)
    parser.add_argument("--docker-command", default="docker")
    args = parser.parse_args()

    if args.duration_seconds <= 0:
        parser.error("--duration-seconds must be greater than zero")
    if args.interval_seconds <= 0:
        parser.error("--interval-seconds must be greater than zero")

    try:
        count = sample(
            args.output,
            args.duration_seconds,
            args.interval_seconds,
            args.docker_command,
        )
    except (
        OSError,
        subprocess.CalledProcessError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        print(f"Container sampling failed: {exc}", file=sys.stderr)
        return 1

    print(f"Wrote {count} sample(s) to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
