"""Check the replayable AWGN demo from the shipped CLI."""

import csv
import json
from pathlib import Path
import subprocess
import sys


def test_awgn_demo_emits_plot_replay_metadata_and_burst_denominators(tmp_path):
    script = Path(__file__).resolve().parents[1] / "experiments" / "demo_sync.py"
    command = [
        sys.executable, "-I", str(script), "awgn", "--output-dir", str(tmp_path),
        "--calibration-trials", "128", "--trials", "12", "--snr-db", "-15", "20",
    ]
    subprocess.run(command, check=True, capture_output=True, text=True)
    metadata_path = tmp_path / "g3_awgn.json"
    csv_path = tmp_path / "g3_awgn.csv"
    png_path = tmp_path / "g3_awgn.png"
    first_metadata, first_csv = metadata_path.read_bytes(), csv_path.read_bytes()
    metadata = json.loads(first_metadata)
    assert metadata["cfo_hz"] == 0
    assert metadata["calibration_trials_per_null"] == 128
    assert metadata["scs_hz"] == 30_000
    assert png_path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    with csv_path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [float(row["snr_db"]) for row in rows] == [-15, 20]
    for row in rows:
        assert int(row["trials"]) == 12
        assert 0 <= int(row["pss_correct"]) <= 12
        assert int(row["pci_correct"]) <= int(row["sss_correct"]) <= 12
        assert float(row["pd_pci"]) == int(row["pci_correct"]) / 12
    subprocess.run(command, check=True, capture_output=True, text=True)
    assert metadata_path.read_bytes() == first_metadata
    assert csv_path.read_bytes() == first_csv
