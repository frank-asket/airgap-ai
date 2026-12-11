import json
import subprocess
from typing import Any

import pytest

from scripts.sample_container_resources import collect_sample, parse_stats_line


def test_parse_stats_line_normalizes_docker_fields() -> None:
    row = parse_stats_line(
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
        parse_stats_line('{"CPUPerc":"1%"}', "2026-12-11T15:00:00+00:00")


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
            stdout='{"Name":"ollama","ID":"def456","CPUPerc":"50%"}\\n',
            stderr="",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)
    rows = collect_sample("docker")
    assert len(rows) == 1
    assert rows[0]["container_name"] == "ollama"
    assert rows[0]["cpu_percent"] == "50%"
