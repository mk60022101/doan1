"""Run the G5 acceptance demo through its CLI."""

import json
from pathlib import Path
import subprocess
import sys

import pytest


def test_a1_demo_records_replayable_signed_cfo_recovery(tmp_path):
    script = Path(__file__).resolve().parents[1] / "experiments" / "demo_sync.py"
    output = tmp_path / "g5_a1.json"
    command = [sys.executable, "-I", str(script), "a1", "--output-dir", str(tmp_path)]
    subprocess.run(command, check=True, capture_output=True, text=True)
    report = output.read_bytes()
    subprocess.run(command, check=True, capture_output=True, text=True)

    assert output.read_bytes() == report
    evidence = json.loads(report)
    assert evidence["g5_passed"]
    assert evidence["scs_hz"] == 15_000
    assert evidence["grid_spacing_hz"] == 7_500
    rows = evidence["cases"]
    assert [row["injected_cfo_hz"] for row in rows] == pytest.approx([
        0, 17_986.447639, -17_986.447639, 143_891.581112, -143_891.581112,
    ])
    assert {row["grid_limit_hz"] for row in rows} == {22_500, 150_000}
    for row in rows:
        assert row["a0"]["applied_cfo_hz"] == 0
        assert row["a1"]["timing"] == row["timing"]
        assert row["a1"]["pci"] == row["pci"]
        error = row["a1"]["coarse_cfo_hz"] - row["injected_cfo_hz"]
        assert abs(error) <= evidence["grid_spacing_hz"] / 2
