"""A0, A1 and A2 synchronization procedures."""

from dataclasses import dataclass, replace
from functools import cache
import math
from numbers import Integral

import numpy as np
from scipy.signal import correlate

from . import channel, ofdm, sequences


_SSS_OFFSET = (ofdm.SSS_SYMBOL - ofdm.PSS_SYMBOL) * (ofdm.N_FFT + ofdm.CP_LENGTH)


@dataclass(frozen=True)
class A0Config:
    """Shared search limits and normalized detection thresholds for A0, A1, and A2."""

    scs_hz: int = 30_000
    max_burst_start: int = 511
    pss_threshold: float = 0.5
    sss_threshold: float = 0.5
    max_abs_cfo_hz: float = 18_000.0

    def __post_init__(self):
        sample_rate_hz = ofdm.sample_rate_hz(self.scs_hz)
        if not isinstance(self.max_burst_start, Integral) or self.max_burst_start < 0:
            raise ValueError("max_burst_start must be a nonnegative integer")
        for threshold in (self.pss_threshold, self.sss_threshold):
            if not 0 < threshold <= 1:
                raise ValueError("detector thresholds must be in (0, 1]")
        max_grid_limit_hz = (sample_rate_hz - self.scs_hz) / 2
        if not 0 <= self.max_abs_cfo_hz <= max_grid_limit_hz:
            raise ValueError("max_abs_cfo_hz must be nonnegative and keep the grid below Nyquist")

    @property
    def cfo_grid_limit_hz(self) -> float:
        """Return the absolute A1 grid endpoint after rounding outward."""
        spacing_hz = self.scs_hz / 2
        return math.ceil(self.max_abs_cfo_hz / spacing_hz) * spacing_hz


@dataclass(frozen=True)
class A0Result:
    """PSS timing candidate, accepted cell identities, and CFO in hertz."""

    timing: int
    pss_score: float
    sss_score: float | None = None
    nid2: int | None = None
    nid1: int | None = None
    pci: int | None = None
    applied_cfo_hz: float = 0.0
    coarse_cfo_hz: float | None = None
    residual_cfo_hz: float | None = None

    @property
    def pss_accepted(self) -> bool:
        return self.nid2 is not None

    @property
    def sss_accepted(self) -> bool:
        return self.nid1 is not None


@cache
def _pss_templates() -> np.ndarray:
    grids = np.stack([ofdm.create_ssb_grid(0, nid2)[ofdm.PSS_SYMBOL] for nid2 in range(3)])
    return ofdm.ofdm_modulate(grids, cp_length=0).reshape(3, ofdm.N_FFT)


@cache
def _sss_templates(nid2: int) -> np.ndarray:
    return np.stack([sequences.generate_sss(nid1, nid2) for nid1 in range(336)])


def _search_pss(search: np.ndarray) -> tuple[int, int, float]:
    n_fft = ofdm.N_FFT
    cumulative_energy = np.concatenate(([0.0], np.cumsum(np.abs(search) ** 2)))
    window_energy = cumulative_energy[n_fft:] - cumulative_energy[:-n_fft]
    templates = _pss_templates()
    correlations = np.stack(
        [correlate(search, template, mode="valid", method="fft") for template in templates],
        axis=1,
    )
    normalizer = window_energy[:, None] * np.sum(np.abs(templates) ** 2, axis=1)
    scores = np.divide(
        np.abs(correlations) ** 2, normalizer,
        out=np.zeros_like(normalizer), where=normalizer > 0,
    )
    offset, nid2 = np.unravel_index(scores.argmax(), scores.shape)
    return int(offset), int(nid2), min(float(scores[offset, nid2]), 1.0)


def _search_sss(samples: np.ndarray, nid2: int) -> tuple[int, float]:
    symbols = ofdm.ofdm_demodulate(samples, cp_length=0)[0, ofdm.SYNC_SUBCARRIERS]
    energy = np.vdot(symbols, symbols).real
    if energy == 0:
        return 0, 0.0
    correlations = np.einsum("ij,j->i", _sss_templates(nid2), symbols)
    scores = np.abs(correlations) ** 2 / (symbols.size * energy)
    nid1 = int(scores.argmax())
    return nid1, min(float(scores[nid1]), 1.0)


def _prepare_capture(waveform, config: A0Config) -> tuple[np.ndarray, slice]:
    waveform = np.asarray(waveform, dtype=np.complex128)
    cp_length, n_fft = ofdm.CP_LENGTH, ofdm.N_FFT
    pss_stop = cp_length + config.max_burst_start + n_fft
    if waveform.ndim != 1 or waveform.size < pss_stop + _SSS_OFFSET:
        raise ValueError("capture must cover the full PSS search and corresponding SSS windows")
    if not np.all(np.isfinite(waveform)):
        raise ValueError("capture samples must be finite")
    return waveform, slice(cp_length, pss_stop)


def _detect_pss(waveform: np.ndarray, config: A0Config, pss_window: slice) -> A0Result:
    offset, nid2, pss_score = _search_pss(waveform[pss_window])
    timing = pss_window.start + offset
    return A0Result(timing, pss_score, nid2=nid2 if pss_score >= config.pss_threshold else None)


def _detect_sss(waveform: np.ndarray, config: A0Config, pss: A0Result) -> A0Result:
    if pss.nid2 is None:
        return pss
    sss_start = pss.timing + _SSS_OFFSET
    nid1, sss_score = _search_sss(waveform[sss_start:sss_start + ofdm.N_FFT], pss.nid2)
    if sss_score < config.sss_threshold:
        return replace(pss, sss_score=sss_score)
    return replace(pss, sss_score=sss_score, nid1=nid1, pci=sequences.pci_from_ids(nid1, pss.nid2))


def _detect_pss_sss(waveform: np.ndarray, config: A0Config, pss_window: slice) -> A0Result:
    return _detect_sss(waveform, config, _detect_pss(waveform, config, pss_window))


def detect_a0(waveform, config: A0Config) -> A0Result:
    """Detect PSS and SSS without CFO compensation.

    Timing is the sample index of the useful PSS start. The search includes
    every burst start from zero through config.max_burst_start.
    """
    capture, pss_window = _prepare_capture(waveform, config)
    return _detect_pss_sss(capture, config, pss_window)


def _estimate_coarse_cfo(search: np.ndarray, config: A0Config, sample_rate_hz: int) -> float:
    spacing_hz = config.scs_hz / 2
    limit = int(config.cfo_grid_limit_hz / spacing_hz)

    def rank(index: int) -> tuple[float, int, int]:
        # Starting derotation at the search window only shifts the common phase.
        compensated = channel.apply_cfo(search, -index * spacing_hz, sample_rate_hz)
        _, _, score = _search_pss(compensated)
        return score, -abs(index), -index

    return max(range(-limit, limit + 1), key=rank) * spacing_hz


def detect_a1(waveform, config: A0Config) -> A0Result:
    """Estimate signed CFO from PSS, then detect PSS and SSS after compensation."""
    capture, pss_window = _prepare_capture(waveform, config)
    sample_rate_hz = ofdm.sample_rate_hz(config.scs_hz)
    estimate_hz = _estimate_coarse_cfo(capture[pss_window], config, sample_rate_hz)
    compensated = channel.apply_cfo(capture, -estimate_hz, sample_rate_hz)
    result = _detect_pss_sss(compensated, config, pss_window)
    return replace(result, applied_cfo_hz=estimate_hz, coarse_cfo_hz=estimate_hz)


def _estimate_residual_cfo(capture: np.ndarray, timing: int, scs_hz: int) -> float | None:
    cp_length, n_fft = ofdm.CP_LENGTH, ofdm.N_FFT
    correlation = 0j
    for useful_start in (timing, timing + _SSS_OFFSET):
        prefix_start = useful_start - cp_length
        if prefix_start < 0 or useful_start + n_fft > capture.size:
            continue
        prefix_start += cp_length // 4
        prefix = capture[prefix_start:useful_start]
        tail = capture[prefix_start + n_fft:useful_start + n_fft]
        # The later tail advances by a signed phase over one FFT period.
        correlation += np.vdot(prefix, tail)
    if correlation == 0 or not np.isfinite(correlation):
        return None
    return float(np.angle(correlation) * scs_hz / (2 * np.pi))


def detect_a2(waveform, config: A0Config) -> A0Result:
    """Refine the signed coarse CFO with timed cyclic-prefix correlation."""
    capture, pss_window = _prepare_capture(waveform, config)
    sample_rate_hz = ofdm.sample_rate_hz(config.scs_hz)
    coarse_hz = _estimate_coarse_cfo(capture[pss_window], config, sample_rate_hz)
    compensated = channel.apply_cfo(capture, -coarse_hz, sample_rate_hz)
    pss = _detect_pss(compensated, config, pss_window)
    residual_hz = (
        _estimate_residual_cfo(compensated, pss.timing, config.scs_hz) if pss.pss_accepted else None
    )
    applied_hz = coarse_hz
    if residual_hz is not None:
        applied_hz += residual_hz
        compensated = channel.apply_cfo(capture, -applied_hz, sample_rate_hz)
        pss = _detect_pss(compensated, config, pss_window)
    result = _detect_sss(compensated, config, pss)
    return replace(result, applied_cfo_hz=applied_hz, coarse_cfo_hz=coarse_hz, residual_cfo_hz=residual_hz)
