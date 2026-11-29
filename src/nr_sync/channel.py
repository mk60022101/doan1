"""AWGN, multipath, Doppler and CFO channel models."""

import math

import numpy as np


def add_awgn(signal, snr_db: float, rng=None, *, reference_power: float | None = None):
    """Add circular complex AWGN at the requested SNR.

    By default, use the capture's mean squared magnitude. Pass reference_power
    to use the useful signal windows or set the noise level for a null capture.
    """
    samples = np.asarray(signal)
    if snr_db == math.inf:
        return samples.copy()
    if not math.isfinite(snr_db):
        raise ValueError("SNR must be finite or positive infinity")
    samples = samples.astype(np.complex128, copy=False)
    if reference_power is None:
        if samples.size == 0:
            raise ValueError("cannot measure reference power on an empty capture")
        reference_power = float(np.mean(np.abs(samples) ** 2))
    if not math.isfinite(reference_power) or reference_power < 0:
        raise ValueError("reference power must be finite and nonnegative")
    if reference_power == 0:
        return samples.copy()
    if rng is None:
        rng = np.random.default_rng()
    sigma = (math.sqrt(reference_power) / math.sqrt(2)) * 10.0 ** (-snr_db / 20)
    noise = rng.standard_normal(samples.shape) + 1j * rng.standard_normal(samples.shape)
    return samples + sigma * noise


def apply_multipath(signal, taps, delays):
    """Apply complex multipath taps at sample delays."""
    raise NotImplementedError


def apply_doppler(signal, frequency_hz: float, sample_rate_hz: float):
    """Apply a Doppler frequency shift to a complex waveform."""
    raise NotImplementedError


def apply_cfo(signal, cfo_hz: float, sample_rate_hz: float):
    """Apply carrier-frequency offset to a complex waveform."""
    raise NotImplementedError
