"""Check the channel demo CLI and deterministic C4 evidence."""

import json
from pathlib import Path
import subprocess
import sys

import pytest


def test_channel_demo_replays_c4_evidence(tmp_path):
    script = Path(__file__).resolve().parents[1] / "experiments" / "demo_sync.py"
    output_dir = tmp_path / "results" / "g4"
    command = [sys.executable, "-I", str(script), "channel", "--seed", "42"]
    first_run = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True)
    assert first_run.returncode == 0, first_run.stderr
    report_path = output_dir / "g4_channel.json"
    original = report_path.read_bytes()
    report = json.loads(original)
    assert report["seed"] == 42
    assert report["c4_passed"]
    assert report["profile"]["rms_delay_spread_ns"] == 100
    assert [row["scs_hz"] for row in report["tdl_a"]] == [15_000, 30_000, 60_000]
    assert [row["delays_samples"][-1] for row in report["tdl_a"]] == [7, 15, 30]
    for row in report["tdl_a"]:
        assert row["sample_rate_hz"] == row["scs_hz"] * 512
        assert sum(row["powers_linear"]) == pytest.approx(1)
    forward, reverse = report["single_path"]
    assert forward["measured_doppler_hz"] > 0 > reverse["measured_doppler_hz"]
    for row in (forward, reverse):
        assert row["doppler_relative_error"] < 0.01
        assert row["measured_total_hz"] == pytest.approx(row["total_hz"])
    subprocess.run(command + ["--output-dir", str(tmp_path)], cwd=tmp_path, check=True)
    assert (tmp_path / report_path.name).read_bytes() == original
