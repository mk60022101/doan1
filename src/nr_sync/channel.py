"""AWGN, multipath, Doppler and CFO channel models."""

import math

import numpy as np


SPEED_OF_LIGHT_MPS = 299_792_458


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
    """Sum delayed copies of a 1-D capture, retaining the full delayed tail."""
    samples = np.asarray(signal, dtype=np.complex128)
    gains = np.asarray(taps, dtype=np.complex128)
    delays = np.asarray(delays)
    if samples.ndim != 1:
        raise ValueError("signal must be one-dimensional")
    if gains.ndim != 1 or not gains.size or gains.shape != delays.shape:
        raise ValueError("taps and delays must be nonempty one-dimensional arrays of equal length")
    if not np.issubdtype(delays.dtype, np.integer) or np.any(delays < 0):
        raise ValueError("delays must be nonnegative integers")
    if samples.size == 0:
        return samples.copy()
    received = np.zeros(samples.size + int(delays.max()), dtype=np.complex128)
    for gain, delay in zip(gains, map(int, delays), strict=True):
        received[delay:delay + samples.size] += gain * samples
    return received


def quantize_pdp(normalized_delays, powers_db, rms_delay_spread_ns: float, sample_rate_hz: float):
    """Return sorted sample delays and unit-sum linear powers for a delay profile."""
    delays = np.asarray(normalized_delays, dtype=np.float64)
    powers_db = np.asarray(powers_db, dtype=np.float64)
    if delays.ndim != 1 or not delays.size or delays.shape != powers_db.shape:
        raise ValueError("delays and powers must be nonempty one-dimensional arrays of equal length")
    if np.any(delays < 0) or not np.all(np.isfinite(delays)) or not np.all(np.isfinite(powers_db)):
        raise ValueError("profile delays must be finite and nonnegative, and powers must be finite")
    if not math.isfinite(rms_delay_spread_ns) or rms_delay_spread_ns < 0:
        raise ValueError("RMS delay spread must be finite and nonnegative")
    if not math.isfinite(sample_rate_hz) or sample_rate_hz <= 0:
        raise ValueError("sample rate must be finite and positive")
    sample_delays = np.rint(delays * rms_delay_spread_ns * 1e-9 * sample_rate_hz).astype(np.int64)
    bins, bin_indices = np.unique(sample_delays, return_inverse=True)
    powers = 10.0 ** ((powers_db - powers_db.max()) / 10.0)
    bin_powers = np.bincount(bin_indices, weights=powers)
    return bins, bin_powers / bin_powers.sum()


def draw_taps(powers_linear, rng: np.random.Generator):
    """Draw one complex Gaussian gain per delay bin with expected power equal to the bin power."""
    deviation = np.sqrt(np.asarray(powers_linear, dtype=np.float64) / 2.0)
    return deviation * (rng.standard_normal(deviation.shape) + 1j * rng.standard_normal(deviation.shape))


def doppler_hz(speed_mps: float, carrier_hz: float, angle_rad: float) -> float:
    """Return the signed Doppler shift for the velocity angle to the line of sight."""
    return (speed_mps / SPEED_OF_LIGHT_MPS) * carrier_hz * math.cos(angle_rad)


def oscillator_cfo_hz(carrier_hz: float, ppm: float) -> float:
    """Convert signed oscillator error in parts per million into hertz."""
    return ppm * 1e-6 * carrier_hz


def apply_doppler(signal, frequency_hz: float, sample_rate_hz: float):
    """Apply a Doppler frequency shift to a complex waveform."""
    return apply_cfo(signal, frequency_hz, sample_rate_hz)


def apply_cfo(signal, cfo_hz: float, sample_rate_hz: float):
    """Apply a burst-constant shift. Positive CFO advances phase from sample zero."""
    if not math.isfinite(sample_rate_hz) or sample_rate_hz <= 0:
        raise ValueError("sample rate must be finite and positive")
    if not math.isfinite(cfo_hz):
        raise ValueError("frequency offset must be finite")
    samples = np.asarray(signal, dtype=np.complex128)
    if samples.ndim != 1:
        raise ValueError("signal must be one-dimensional")
    phase = (2 * np.pi * (cfo_hz / sample_rate_hz)) * np.arange(samples.size)
    return samples * np.exp(1j * phase)
