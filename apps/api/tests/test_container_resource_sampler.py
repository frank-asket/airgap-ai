import json
import subprocess
from typing import Any

import pytest

from scripts import sample_container_resources as sampler


def test_parse_stats_line_normalizes_docker_fields() -> None:
    row = sampler.parse_stats_line(
        json.dumps(
            {
                "Name": "nya-api-1",
                "ID": "abc123",
                "CPUPerc": "12.50%",
                "MemUsage": "256MiB / 2GiB",
                "MemPerc": "12.50%",
                "NetIO": "1.2kB / 3.4kB",
                "BlockIO": "0B / 0B",
                "PIDs": "18",
            }
        ),
        "2026-12-11T15:00:00+00:00",
    )
    assert row["container_name"] == "nya-api-1"
    assert row["container_id"] == "abc123"
    assert row["cpu_percent"] == "12.50%"
    assert row["memory_usage"] == "256MiB / 2GiB"
    assert row["pids"] == "18"


def test_parse_stats_line_rejects_unidentified_container() -> None:
    with pytest.raises(ValueError, match="no container name or ID"):
        sampler.parse_stats_line(
            '{"CPUPerc":"1%"}', "2026-12-11T15:00:00+00:00"
        )


def test_collect_sample_invokes_docker_stats(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        assert args[0] == [
            "docker",
            "stats",
            "--no-stream",
            "--format",
            "{{json .}}",
        ]
        return subprocess.CompletedProcess(
            args[0],
            0,
            stdout='{"Name":"ollama","ID":"def456","CPUPerc":"50%"}\n',
            stderr="",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)
    rows = sampler.collect_sample("docker")
    assert len(rows) == 1
    assert rows[0]["container_name"] == "ollama"
    assert rows[0]["cpu_percent"] == "50%"


def test_sample_flushes_csv_and_stops_on_keyboard_interrupt(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        sampler,
        "collect_sample",
        lambda _command: [
            {
                "timestamp_utc": "2026-12-11T15:00:00+00:00",
                "container_name": "ollama",
                "container_id": "def456",
                "cpu_percent": "50%",
                "memory_usage": "1GiB / 8GiB",
                "memory_percent": "12.5%",
                "network_io": "0B / 0B",
                "block_io": "0B / 0B",
                "pids": "10",
            }
        ],
    )

    def interrupt(_seconds: float) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(sampler.time, "sleep", interrupt)
    output = tmp_path / "container-stats.csv"
    count = sampler.sample(output, 60, 1.0)
    assert count == 1
    content = output.read_text(encoding="utf-8")
    assert "container_name" in content
    assert "ollama" in content
