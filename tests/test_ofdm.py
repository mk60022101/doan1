"""Resource mapping and double-precision CP-OFDM checks."""

import numpy as np
import pytest

from nr_sync import ofdm, sequences


def test_ssb_populates_only_the_standard_pss_and_sss_positions():
    grid = ofdm.create_ssb_grid(335, 2)
    expected = np.zeros((4, 240), dtype=np.complex128)
    expected[0, 56:183] = sequences.generate_pss(2)
    expected[2, 56:183] = sequences.generate_sss(335, 2)
    np.testing.assert_array_equal(grid, expected)


@pytest.mark.parametrize("scs_hz", [15_000, 30_000, 60_000])
def test_ssb_round_trip_with_unitary_scaling_and_exact_prefixes(scs_hz):
    assert ofdm.sample_rate_hz(scs_hz) == 512 * scs_hz
    grid = ofdm.create_ssb_grid(123, 1)
    waveform = ofdm.ofdm_modulate(grid, 512, 36)
    assert waveform.shape == (2192,)
    symbols = waveform.reshape(4, 548)
    np.testing.assert_array_equal(symbols[:, :36], symbols[:, -36:])
    np.testing.assert_allclose(
        np.sum(np.abs(symbols[:, 36:]) ** 2, axis=1),
        np.sum(np.abs(grid) ** 2, axis=1),
        rtol=1e-14,
    )
    recovered = ofdm.ofdm_demodulate(waveform, 512, 36)
    assert recovered.dtype == np.complex128
    assert np.linalg.norm(recovered - grid) / np.linalg.norm(grid) < 1e-10


@pytest.mark.parametrize(("grid_index", "fft_bin"), [(0, -120), (120, 0), (239, 119)])
def test_grid_index_produces_expected_complex_tone(grid_index, fft_bin):
    grid = np.zeros((1, 240), dtype=np.complex128)
    grid[0, grid_index] = 1j
    phase_steps = (fft_bin * np.arange(512)) % 512
    expected = 1j * np.exp(2j * np.pi * phase_steps / 512) / np.sqrt(512)
    waveform = ofdm.ofdm_modulate(grid, 512, 0)
    np.testing.assert_allclose(waveform, expected, atol=1e-14)
    np.testing.assert_allclose(ofdm.ofdm_demodulate(expected, 512, 0), grid, atol=1e-14)


def test_non_ssb_scs_and_partial_ofdm_symbol_are_rejected():
    with pytest.raises(ValueError, match="SCS"):
        ofdm.sample_rate_hz(120_000)
    with pytest.raises(ValueError, match="complete"):
        ofdm.ofdm_demodulate(np.zeros(547), 512, 36)
