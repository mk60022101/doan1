"""Checks for AWGN and the burst-constant UAV channel."""

import hashlib
from pathlib import Path

import numpy as np
import pytest
import yaml

from nr_sync import channel, ofdm


TDL_A_PROFILE = Path(__file__).resolve().parents[1] / "configs" / "tdl_a.yaml"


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


def test_multipath_preserves_delayed_tail_and_sums_coincident_taps():
    signal = np.array([1, 0, 0, 0, 1])
    received = channel.apply_multipath(signal, [3, 2j, 1 - 2j], [3, 0, 3])
    np.testing.assert_array_equal(received, [2j, 0, 0, 4 - 2j, 2j, 0, 0, 4 - 2j])
    assert received.dtype == np.complex128


@pytest.mark.parametrize("delays", [[0.5], [-1], [0, 1], []])
def test_multipath_rejects_invalid_sample_delays(delays):
    with pytest.raises(ValueError):
        channel.apply_multipath([1], [1], delays)


def test_quantize_pdp_sorts_delays_and_combines_linear_powers():
    delays, powers = channel.quantize_pdp([2, 0, 0.4], [-10, 0, -10], 100, 10e6)
    np.testing.assert_array_equal(delays, [0, 2])
    np.testing.assert_allclose(powers, [1.1 / 1.2, 0.1 / 1.2])


def test_tdl_a_taps_match_tr_38_901_reference():
    profile = yaml.safe_load(TDL_A_PROFILE.read_text(encoding="utf-8"))
    taps = "".join(f"{delay:.4f} {power:.1f}\n" for delay, power in profile["taps"])
    # SHA-256 of the tap rows transcribed directly from V17.0.0 Table 7.7.2-1.
    assert hashlib.sha256(taps.encode("ascii")).hexdigest() == (
        "098779243cf9228bff312bfbe0ac9146cfea1b420cc3215e7199ba7748e6dc1c"
    )


@pytest.mark.parametrize(("scs_hz", "max_delay"), [(15_000, 7), (30_000, 15), (60_000, 30)])
def test_tdl_a_profile_quantization(scs_hz, max_delay):
    profile = yaml.safe_load(TDL_A_PROFILE.read_text(encoding="utf-8"))
    normalized_delays, powers_db = zip(*profile["taps"])
    delays, powers = channel.quantize_pdp(
        normalized_delays, powers_db, profile["rms_delay_spread_ns"], ofdm.sample_rate_hz(scs_hz),
    )
    assert delays[0] == 0
    assert delays[-1] == max_delay
    assert len(delays) < 23
    assert np.all(np.diff(delays) > 0)
    assert np.sum(powers) == pytest.approx(1)


def test_draw_taps_replays_and_preserves_expected_bin_powers():
    powers = np.array([0.3, 0.7])
    rng = np.random.default_rng(42)
    taps = channel.draw_taps(powers, rng)
    np.testing.assert_array_equal(taps, channel.draw_taps(powers, np.random.default_rng(42)))
    draws = np.array([channel.draw_taps(powers, rng) for _ in range(6000)])
    np.testing.assert_allclose(np.mean(np.abs(draws) ** 2, axis=0), powers, rtol=0.05)
    np.testing.assert_allclose(np.mean(draws, axis=0), [0, 0], atol=0.03)


@pytest.mark.parametrize(("angle_rad", "expected_hz"), [(0, 486.4476), (np.pi, -486.4476)])
def test_single_path_doppler_matches_physics_and_phase_slope(angle_rad, expected_hz):
    fs = ofdm.sample_rate_hz(15_000)
    frequency = channel.doppler_hz(150 / 3.6, 3.5e9, angle_rad)
    assert frequency == pytest.approx(expected_hz, abs=1e-4)
    signal = channel.apply_multipath(np.ones(512), [0.5 + 0.5j], [3])[3:]
    received = channel.apply_doppler(signal, frequency, fs)
    measured_hz = np.angle(np.vdot(received[:-1], received[1:])) * fs / (2 * np.pi)
    assert measured_hz == pytest.approx(expected_hz, rel=0.01)
    np.testing.assert_allclose(np.abs(received), np.abs(signal))


def test_zero_shift_and_perpendicular_doppler():
    assert channel.doppler_hz(150 / 3.6, 3.5e9, np.pi / 2) == pytest.approx(0, abs=1e-12)
    signal = np.array([1j, 0, 3])
    np.testing.assert_array_equal(channel.apply_cfo(signal, 0, 1000), signal)
    with pytest.raises(ValueError):
        channel.apply_cfo(signal, 1, 0)


@pytest.mark.parametrize("ppm", [-5, 5])
def test_oscillator_shift_adds_to_doppler(ppm):
    fs = ofdm.sample_rate_hz(15_000)
    frequency = channel.doppler_hz(150 / 3.6, 3.5e9, 0)
    oscillator = channel.oscillator_cfo_hz(3.5e9, ppm)
    assert oscillator == pytest.approx(ppm * 3500)
    signal = np.full(1024, 1 + 2j)
    received = channel.apply_cfo(channel.apply_doppler(signal, frequency, fs), oscillator, fs)
    combined = channel.apply_cfo(signal, frequency + oscillator, fs)
    np.testing.assert_allclose(received, combined)
    measured_hz = np.angle(np.vdot(combined[:-1], combined[1:])) * fs / (2 * np.pi)
    assert measured_hz == pytest.approx(frequency + oscillator)
