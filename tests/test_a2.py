"""Targeted checks for the cyclic-prefix CFO refinement in A2."""

import numpy as np
import pytest

from nr_sync import channel, ofdm, synchronizer


NID1, NID2 = 77, 2


def _burst():
    return ofdm.ofdm_modulate(ofdm.create_ssb_grid(NID1, NID2))


def _received(burst, config, start, cfo_hz):
    capture = np.pad(burst * np.exp(0.71j), (start, config.max_burst_start - start))
    return channel.apply_cfo(capture, cfo_hz, ofdm.sample_rate_hz(config.scs_hz))


def _assert_identity(result, start):
    assert result.timing == start + ofdm.CP_LENGTH
    assert (result.nid1, result.nid2, result.pci) == (NID1, NID2, 3 * NID1 + NID2)


@pytest.mark.parametrize("scs_hz", ofdm.SCS_VALUES_HZ)
@pytest.mark.parametrize(("offset", "coarse", "start"), [
    (0, 0, 123),
    (0.5, 0.5, 0),
    (-0.5, -0.5, 511),
    (0.625, 0.5, 511),
    (-0.625, -0.5, 0),
    (0.375, 0.5, 123),
    (-0.375, -0.5, 123),
])
def test_a2_refines_the_signed_residual_and_recovers_identity(scs_hz, offset, coarse, start):
    config = synchronizer.A0Config(scs_hz=scs_hz, max_abs_cfo_hz=scs_hz)
    cfo_hz = offset * scs_hz
    received = _received(_burst(), config, start, cfo_hz)
    a1 = synchronizer.detect_a1(received, config)
    a2 = synchronizer.detect_a2(received, config)

    _assert_identity(a2, start)
    assert a2.coarse_cfo_hz == a1.coarse_cfo_hz == coarse * scs_hz
    assert a2.residual_cfo_hz == pytest.approx((offset - coarse) * scs_hz, abs=1e-8, rel=0)
    assert a2.applied_cfo_hz == pytest.approx(cfo_hz, abs=1e-8, rel=0)
    if offset != coarse:
        assert abs(a2.applied_cfo_hz - cfo_hz) < abs(a1.applied_cfo_hz - cfo_hz)


@pytest.mark.parametrize("empty_symbol", [ofdm.PSS_SYMBOL, ofdm.SSS_SYMBOL])
def test_a2_uses_either_prefix_and_ignores_the_first_quarter(empty_symbol):
    config = synchronizer.A0Config()
    burst = _burst()
    symbol_samples = ofdm.N_FFT + ofdm.CP_LENGTH
    for symbol in (ofdm.PSS_SYMBOL, ofdm.SSS_SYMBOL):
        cp_start = symbol * symbol_samples
        burst[cp_start:cp_start + ofdm.CP_LENGTH // 4] *= -100j
        if symbol == empty_symbol:
            burst[cp_start + ofdm.CP_LENGTH // 4:cp_start + ofdm.CP_LENGTH] = 0

    start, cfo_hz = 0, 18_750
    result = synchronizer.detect_a2(_received(burst, config, start, cfo_hz), config)

    _assert_identity(result, start)
    assert result.applied_cfo_hz == pytest.approx(cfo_hz, abs=1e-8, rel=0)


def test_a2_falls_back_to_coarse_when_cp_correlation_is_zero():
    config = synchronizer.A0Config()
    burst = _burst()
    for symbol in (ofdm.PSS_SYMBOL, ofdm.SSS_SYMBOL):
        cp_start = symbol * (ofdm.N_FFT + ofdm.CP_LENGTH)
        burst[cp_start:cp_start + ofdm.CP_LENGTH] = 0
    start = 123
    received = _received(burst, config, start, 18_750)
    a1 = synchronizer.detect_a1(received, config)

    assert a1.coarse_cfo_hz == 15_000
    _assert_identity(a1, start)
    assert synchronizer.detect_a2(received, config) == a1


def test_a2_falls_back_to_coarse_when_pss_rejects():
    config = synchronizer.A0Config()
    size = ofdm.SSB_SYMBOLS * (ofdm.N_FFT + ofdm.CP_LENGTH) + config.max_burst_start
    capture = np.zeros(size, dtype=complex)
    a1 = synchronizer.detect_a1(capture, config)

    assert not a1.pss_accepted
    assert synchronizer.detect_a2(capture, config) == a1


def test_residual_is_unavailable_when_neither_cp_pair_is_complete():
    capture = np.ones(ofdm.N_FFT - 1, dtype=complex)
    assert synchronizer._estimate_residual_cfo(capture, ofdm.CP_LENGTH, 30_000) is None
