"""AWGN SNR, determinism, and reference-power checks."""

import numpy as np
import pytest

from nr_sync import channel, ofdm


def test_infinite_snr_preserves_the_capture_without_advancing_rng():
    rng = np.random.default_rng(42)
    signal = np.array([0, 1 + 2j, -3j])
    actual = channel.add_awgn(signal, np.inf, rng)
    assert actual.tobytes() == signal.tobytes()
    assert rng.random() == np.random.default_rng(42).random()


def test_awgn_is_seeded_and_meets_snr_using_the_useful_windows():
    waveform = ofdm.ofdm_modulate(ofdm.create_ssb_grid(200, 2), 512, 36)
    signal = np.tile(np.pad(waveform, (123, 388)), 128)
    useful = waveform.reshape(4, 548)[[0, 2], 36:]
    power = np.mean(np.abs(useful) ** 2)
    snr_db = -3
    received = channel.add_awgn(signal, snr_db, np.random.default_rng(321), reference_power=power)
    np.testing.assert_array_equal(
        received,
        channel.add_awgn(signal, snr_db, np.random.default_rng(321), reference_power=power),
    )
    noise = received - signal
    measured = 10 * np.log10(power / np.mean(np.abs(noise) ** 2))
    assert abs(measured - snr_db) < 0.25
    assert np.all(noise[signal == 0] != 0)
    assert np.var(noise.real) == pytest.approx(np.var(noise.imag), rel=0.02)


def test_default_reference_power_and_noise_only_capture():
    rng = np.random.default_rng(31)
    signal = np.full(32, 2j)
    with_signal = channel.add_awgn(signal, 0, rng)
    noise_only = channel.add_awgn(
        np.zeros(32), 0, np.random.default_rng(31), reference_power=4.0,
    )
    np.testing.assert_allclose(with_signal - signal, noise_only)
