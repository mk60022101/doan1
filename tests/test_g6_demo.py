"""Check evidence produced by the A2 acceptance demo."""

import json
from pathlib import Path
import subprocess
import sys

import pytest


def test_a2_demo_records_c3_counts_and_paired_cfo_errors(tmp_path):
    script = Path(__file__).resolve().parents[1] / "experiments" / "demo_sync.py"
    command = [sys.executable, "-I", str(script), "a2", "--output-dir", str(tmp_path)]
    subprocess.run(command, check=True, capture_output=True, text=True)
    report = tmp_path / "g6_a2.json"
    before = report.read_bytes()
    evidence = json.loads(before)

    assert evidence["c3_passed"] and evidence["g6_passed"]
    assert [row["scs_hz"] for row in evidence["c3_by_scs"]] == [15_000, 30_000, 60_000]
    counts = dict(pss=36, sss=36, pci=36, timing=36, all_fields=36)
    for row in evidence["c3_by_scs"]:
        assert row["trials"] == 36
        assert row["correct"] == dict(a0=counts, a1=counts, a2=counts)

    for scs_hz in (15_000, 30_000, 60_000):
        rows = [row for row in evidence["cfo_cases"] if row["scs_hz"] == scs_hz]
        assert sorted(row["injected_cfo_hz"] / scs_hz for row in rows) == [
            -0.625, -0.5, -0.375, 0, 0.375, 0.5, 0.625,
        ]
        for row in rows:
            injected = row["injected_cfo_hz"]
            assert row["a1_error_hz"] == row["a1"]["applied_cfo_hz"] - injected
            assert row["a2_error_hz"] == row["a2"]["applied_cfo_hz"] - injected
            assert row["a2_error_hz"] == pytest.approx(0, abs=1e-8)
            assert row["a2"]["timing"] == row["timing"]
            assert row["a2"]["pci"] == row["pci"]
            if row["off_grid"]:
                assert abs(row["a2_error_hz"]) < abs(row["a1_error_hz"])

    subprocess.run(command, check=True, capture_output=True, text=True)
    assert report.read_bytes() == before
