"""OFDM resource mapping, FFT/IFFT and cyclic-prefix operations."""

from numbers import Integral

import numpy as np

from .sequences import generate_pss, generate_sss

N_FFT = 512
CP_LENGTH = 36
SSB_SYMBOLS = 4
SSB_SUBCARRIERS = 240
PSS_SYMBOL = 0
SSS_SYMBOL = 2
SYNC_SUBCARRIERS = slice(56, 183)
SCS_VALUES_HZ = (15_000, 30_000, 60_000)


def map_resources(grid, symbols):
    """Return a copy of the SSB grid with the supplied (PSS, SSS) mapped."""
    mapped = np.array(grid, dtype=np.complex128, copy=True)
    sequences = np.asarray(symbols)
    if mapped.shape != (SSB_SYMBOLS, SSB_SUBCARRIERS):
        raise ValueError("SSB grid must have shape (4, 240)")
    if sequences.shape != (2, SYNC_SUBCARRIERS.stop - SYNC_SUBCARRIERS.start):
        raise ValueError("PSS and SSS must each contain 127 symbols")
    mapped[PSS_SYMBOL, SYNC_SUBCARRIERS] = sequences[0]
    mapped[SSS_SYMBOL, SYNC_SUBCARRIERS] = sequences[1]
    return mapped


def create_ssb_grid(nid1: int, nid2: int) -> np.ndarray:
    """Create the PSS/SSS-only SSB in TS 38.211 Table 7.4.3.1-1."""
    grid = np.zeros((SSB_SYMBOLS, SSB_SUBCARRIERS), dtype=np.complex128)
    return map_resources(grid, (generate_pss(nid2), generate_sss(nid1, nid2)))


def sample_rate_hz(scs_hz: int) -> int:
    """Return the sample rate for the fixed 512-bin SSB simulation."""
    if scs_hz not in SCS_VALUES_HZ:
        raise ValueError("SCS must be 15000, 30000, or 60000 Hz")
    return N_FFT * int(scs_hz)


def _centered_bins(n_fft: int, cp_length: int) -> slice:
    if not isinstance(n_fft, Integral) or n_fft < SSB_SUBCARRIERS:
        raise ValueError("FFT length must be an integer of at least 240")
    if not isinstance(cp_length, Integral) or not 0 <= cp_length <= n_fft:
        raise ValueError("CP length must be an integer between zero and the FFT length")
    first = n_fft // 2 - SSB_SUBCARRIERS // 2
    return slice(first, first + SSB_SUBCARRIERS)


def ofdm_modulate(grid, n_fft: int = N_FFT, cp_length: int = CP_LENGTH) -> np.ndarray:
    """Convert centered resource-grid rows to a CP-OFDM waveform."""
    bins = _centered_bins(n_fft, cp_length)
    grid = np.asarray(grid, dtype=np.complex128)
    if grid.ndim != 2 or grid.shape[1] != SSB_SUBCARRIERS or grid.shape[0] == 0:
        raise ValueError("resource grid must have shape (nonzero symbols, 240)")
    spectrum = np.zeros((grid.shape[0], n_fft), dtype=np.complex128)
    spectrum[:, bins] = grid
    useful = np.fft.ifft(np.fft.ifftshift(spectrum, axes=-1), norm="ortho")
    prefix = useful[:, n_fft - cp_length:]
    return np.concatenate((prefix, useful), axis=-1).ravel()


def ofdm_demodulate(waveform, n_fft: int = N_FFT, cp_length: int = CP_LENGTH) -> np.ndarray:
    """Remove the prefixes and recover centered resource-grid rows."""
    bins = _centered_bins(n_fft, cp_length)
    waveform = np.asarray(waveform, dtype=np.complex128)
    symbol_length = n_fft + cp_length
    if waveform.ndim != 1 or waveform.size == 0 or waveform.size % symbol_length:
        raise ValueError("waveform must contain one or more complete symbols")
    useful = waveform.reshape(-1, symbol_length)[:, cp_length:]
    spectrum = np.fft.fftshift(np.fft.fft(useful, norm="ortho"), axes=-1)
    return spectrum[:, bins]
