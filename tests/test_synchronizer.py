"""Noiseless waveform acquisition and baseline rejection checks."""

import numpy as np
import pytest

from nr_sync import ofdm, synchronizer


@pytest.mark.parametrize("scs_hz", ofdm.SCS_VALUES_HZ)
@pytest.mark.parametrize("detect", [synchronizer.detect_a0, synchronizer.detect_a1, synchronizer.detect_a2])
def test_c3_recovers_all_fields_on_36_noiseless_bursts_per_scs(scs_hz, detect):
    rng = np.random.default_rng(scs_hz)
    config = synchronizer.A0Config(scs_hz=scs_hz)
    offsets = [0, 511, *rng.integers(0, 512, size=34)]
    for offset in offsets:
        nid1, nid2 = int(rng.integers(336)), int(rng.integers(3))
        waveform = ofdm.ofdm_modulate(ofdm.create_ssb_grid(nid1, nid2), 512, 36)
        capture = np.pad(waveform, (offset, 511 - offset))
        capture *= np.exp(1j * rng.uniform(-np.pi, np.pi))
        result = detect(capture, config)
        assert result.pss_accepted and result.sss_accepted
        assert (result.timing, result.nid2, result.nid1, result.pci) == (
            offset + 36, nid2, nid1, 3 * nid1 + nid2,
        )
        assert result.applied_cfo_hz == pytest.approx(0, abs=1e-8)


def test_a0_rejects_silence_and_does_not_accept_sss_in_pss_only_burst():
    config = synchronizer.A0Config()
    silent = synchronizer.detect_a0(np.zeros(2703), config)
    assert not silent.pss_accepted and not silent.sss_accepted
    assert silent.nid2 is None and silent.nid1 is None and silent.pci is None

    grid = ofdm.create_ssb_grid(100, 1)
    grid[2] = 0
    pss_only = np.pad(ofdm.ofdm_modulate(grid, 512, 36), (123, 388))
    result = synchronizer.detect_a0(pss_only, config)
    assert result.pss_accepted and result.nid2 == 1 and result.timing == 159
    assert not result.sss_accepted and result.nid1 is None and result.pci is None
    assert result.sss_score == 0


def test_a0_rejects_capture_without_full_search_window():
    with pytest.raises(ValueError, match="capture"):
        synchronizer.detect_a0(np.zeros(512), synchronizer.A0Config())


def test_a0_rejects_nonfinite_sss_samples():
    capture = np.pad(ofdm.ofdm_modulate(ofdm.create_ssb_grid(21, 1)), (40, 471))
    capture[40 + 2 * 548 + 36] = np.nan
    with pytest.raises(ValueError, match="finite"):
        synchronizer.detect_a0(capture, synchronizer.A0Config())
