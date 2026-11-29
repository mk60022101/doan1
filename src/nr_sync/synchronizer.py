"""A0, A1 and A2 synchronization procedures."""

from dataclasses import dataclass
from functools import cache
from numbers import Integral

import numpy as np
from scipy.signal import correlate

from . import ofdm, sequences


@dataclass(frozen=True)
class A0Config:
    """Search limits and normalized detection thresholds for A0."""

    scs_hz: int = 30_000
    max_burst_start: int = 511
    pss_threshold: float = 0.5
    sss_threshold: float = 0.5

    def __post_init__(self):
        ofdm.sample_rate_hz(self.scs_hz)
        if not isinstance(self.max_burst_start, Integral) or self.max_burst_start < 0:
            raise ValueError("max_burst_start must be a nonnegative integer")
        for threshold in (self.pss_threshold, self.sss_threshold):
            if not 0 < threshold <= 1:
                raise ValueError("detector thresholds must be in (0, 1]")


@dataclass(frozen=True)
class A0Result:
    """PSS timing candidate and accepted cell identities."""

    timing: int
    pss_score: float
    sss_score: float | None = None
    nid2: int | None = None
    nid1: int | None = None
    pci: int | None = None
    applied_cfo_hz: float = 0.0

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


def detect_a0(waveform, config: A0Config) -> A0Result:
    """Detect PSS and SSS without CFO compensation.

    Timing is the sample index of the useful PSS start. The search includes
    every burst start from zero through config.max_burst_start.
    """
    waveform = np.asarray(waveform, dtype=np.complex128)
    cp_length, n_fft = ofdm.CP_LENGTH, ofdm.N_FFT
    pss_stop = cp_length + config.max_burst_start + n_fft
    sss_offset = (ofdm.SSS_SYMBOL - ofdm.PSS_SYMBOL) * (n_fft + cp_length)
    if waveform.ndim != 1 or waveform.size < pss_stop + sss_offset:
        raise ValueError("capture must cover the full PSS search and corresponding SSS windows")
    if not np.all(np.isfinite(waveform)):
        raise ValueError("capture samples must be finite")
    offset, nid2, pss_score = _search_pss(waveform[cp_length:pss_stop])
    timing = cp_length + offset
    if pss_score < config.pss_threshold:
        return A0Result(timing, pss_score)

    sss_start = timing + sss_offset
    nid1, sss_score = _search_sss(waveform[sss_start:sss_start + n_fft], nid2)
    if sss_score < config.sss_threshold:
        return A0Result(timing, pss_score, sss_score, nid2)
    return A0Result(timing, pss_score, sss_score, nid2, nid1, sequences.pci_from_ids(nid1, nid2))


def detect_a1(waveform, config):
    """Estimate timing and NID1 using the A1 procedure."""
    raise NotImplementedError


def detect_a2(waveform, config):
    """Estimate timing and PCI using the A2 procedure."""
    raise NotImplementedError
