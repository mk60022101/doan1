"""Targeted checks for coarse CFO acquisition."""

from dataclasses import replace

import numpy as np
import pytest

from nr_sync import channel, ofdm, synchronizer


@pytest.mark.parametrize(("cfo_hz", "estimated_hz", "start", "nid2"), [
    (15_000, 15_000, 0, 0),
    (-15_000, -15_000, 511, 1),
    (17_986.447639, 15_000, 511, 2),
    (-17_986.447639, -15_000, 0, 2),
    (22_500, 22_500, 123, 0),
])
def test_a1_recovers_signed_cfo_and_cell_identity(cfo_hz, estimated_hz, start, nid2):
    config = synchronizer.A0Config(scs_hz=15_000)
    nid1 = 77
    burst = ofdm.ofdm_modulate(ofdm.create_ssb_grid(nid1, nid2))
    capture = np.pad(burst, (start, config.max_burst_start - start))
    received = channel.apply_cfo(capture, cfo_hz, ofdm.sample_rate_hz(config.scs_hz))

    result = synchronizer.detect_a1(received, config)

    assert result.timing == start + ofdm.CP_LENGTH
    assert (result.nid1, result.nid2, result.pci) == (nid1, nid2, 3 * nid1 + nid2)
    assert result.coarse_cfo_hz == result.applied_cfo_hz == estimated_hz


@pytest.mark.parametrize("max_abs_cfo_hz", [0, 18_000])
def test_a1_matches_a0_at_zero_cfo(max_abs_cfo_hz):
    config = synchronizer.A0Config(max_abs_cfo_hz=max_abs_cfo_hz)
    capture = ofdm.ofdm_modulate(ofdm.create_ssb_grid(245, 1))
    capture = np.pad(capture, (127, config.max_burst_start - 127))

    a0 = synchronizer.detect_a0(capture, config)

    assert a0.coarse_cfo_hz is None
    assert synchronizer.detect_a1(capture, config) == replace(a0, coarse_cfo_hz=0.0)


def test_a1_prefers_zero_when_all_grid_scores_tie():
    result = synchronizer.detect_a1(np.zeros(2703), synchronizer.A0Config())

    assert result.coarse_cfo_hz == result.applied_cfo_hz == 0.0
    assert result.timing == ofdm.CP_LENGTH
    assert not result.pss_accepted
    assert not result.sss_accepted


def test_a1_prefers_smaller_signed_cfo_at_equal_nonzero_magnitudes(monkeypatch):
    config = synchronizer.A0Config(scs_hz=15_000, max_abs_cfo_hz=7_500)

    def score_nonzero_shifts(samples):
        # A constant capture acquires a phase step only for the +/-7.5 kHz bins.
        shifted = not np.isclose(samples[0], samples[1])
        return 0, 0, 0.25 if shifted else 0.125

    monkeypatch.setattr(synchronizer, "_search_pss", score_nonzero_shifts)

    result = synchronizer.detect_a1(np.ones(2703), config)

    assert result.coarse_cfo_hz == -7_500


@pytest.mark.parametrize("maximum", [-1, np.nan, np.inf, 3_840_000])
def test_config_rejects_invalid_cfo_grid_range(maximum):
    with pytest.raises(ValueError, match="max_abs_cfo_hz"):
        synchronizer.A0Config(scs_hz=15_000, max_abs_cfo_hz=maximum)


@pytest.mark.parametrize("capture", [np.zeros(512), np.full(2703, np.nan)])
def test_a1_rejects_invalid_captures(capture):
    with pytest.raises(ValueError, match="capture"):
        synchronizer.detect_a1(capture, synchronizer.A0Config())
