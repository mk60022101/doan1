"""Independent reference and noiseless tests for the sequence generators."""

import hashlib

import numpy as np
import pytest

from nr_sync import channel, metrics, ofdm, sequences, synchronizer


def _reference_m_sequence(taps, initial_state):
    """Read x(0) through x(126) from a seven-bit shift register."""
    state = sum(bit << index for index, bit in enumerate(initial_state))
    values = []
    for _ in range(127):
        values.append(state & 1)
        feedback = sum((state >> tap) & 1 for tap in taps) % 2
        state = (state >> 1) | (feedback << 6)
    return values


def _reference_pss(nid2):
    x = _reference_m_sequence((0, 4), (0, 1, 1, 0, 1, 1, 1))
    return np.asarray([1 - 2 * x[(n + 43 * nid2) % 127] for n in range(127)], dtype=np.int8)


def _reference_sss(nid1, nid2):
    x0 = _reference_m_sequence((0, 4), (1, 0, 0, 0, 0, 0, 0))
    x1 = _reference_m_sequence((0, 1), (1, 0, 0, 0, 0, 0, 0))
    m0 = 15 * (nid1 // 112) + 5 * nid2
    m1 = nid1 % 112
    return np.asarray(
        [(1 - 2 * x0[(n + m0) % 127]) * (1 - 2 * x1[(n + m1) % 127]) for n in range(127)],
        dtype=np.int8,
    )


def test_modules_import():
    assert all((channel, metrics, ofdm, sequences, synchronizer))


# SHA-256 of signed int8 vectors from TS 38.211 V17.8.0, sections 7.4.2.2.1
# and 7.4.2.3.1, computed separately by expanding the indexed recurrences.
@pytest.mark.parametrize(
    ("nid1", "nid2", "fingerprint"),
    [
        (None, 0, "e0d63726c7c1598e93d355be13a7fb6a27f4de2a6ce1e96808d16730043cbe3f"),
        (None, 1, "f7872101a68d74078252c201b2e43da3394ee191f1188aa5db04104ab4615151"),
        (None, 2, "b2eaabf0606efd18d17a96707cf7bf853a8b9b46fc9b5ef1149f258e7b886c0c"),
        (0, 0, "a56d79e9cb60daee51be5b3c51ca52ab2fb82bbb4dbe2d85f0a5236ce453a7c3"),
        (100, 1, "8ea65de62f7f842c8e8362cab7771dcf6c2aff196a535a10d0ad7ed75e90ee35"),
        (335, 2, "21391b31639e98a0e3dae4995918c39fa69284957eebc7064640e458966a496c"),
    ],
    ids=["pss-0", "pss-1", "pss-2", "sss-0-0", "sss-100-1", "sss-335-2"],
)
def test_sequences_match_fixed_reference_vectors(nid1, nid2, fingerprint):
    if nid1 is None:
        reference = _reference_pss(nid2)
        sequence = sequences.generate_pss(nid2)
    else:
        reference = _reference_sss(nid1, nid2)
        sequence = sequences.generate_sss(nid1, nid2)
    assert hashlib.sha256(reference.tobytes()).hexdigest() == fingerprint
    assert sequence.dtype == np.int8
    np.testing.assert_array_equal(sequence, reference)


def test_sequence_correlations():
    pss = np.asarray([sequences.generate_pss(nid2) for nid2 in range(3)], dtype=np.int16)
    for shift in range(1, 127):
        assert pss[0] @ np.roll(pss[0], shift) == -1
    np.testing.assert_array_equal(pss @ pss.T, [[127, -1, -1], [-1, 127, -1], [-1, -1, 127]])

    candidate_pairs = np.triu_indices(336, k=1)
    for nid2 in range(3):
        candidates = np.asarray(
            [sequences.generate_sss(nid1, nid2) for nid1 in range(336)],
            dtype=np.int16,
        )
        scores = candidates @ candidates.T
        assert set(scores[candidate_pairs]) == {-17, -1, 15}


def test_invalid_sequence_ids_are_rejected():
    with np.testing.assert_raises(ValueError):
        sequences.generate_pss(3)
    with np.testing.assert_raises(ValueError):
        sequences.generate_sss(336, 0)
    with np.testing.assert_raises(ValueError):
        sequences.pci_from_ids(0, 3)


def test_pss_sss_pci_noiseless_exhaustive_100_repetitions():
    """C1 gate: match the reference at every valid ID in 100 repetitions."""
    pss_reference = [_reference_pss(nid2) for nid2 in range(3)]
    sss_reference = [
        [_reference_sss(nid1, nid2) for nid2 in range(3)] for nid1 in range(336)
    ]

    for _ in range(100):
        for nid2 in range(3):
            pss = sequences.generate_pss(nid2)
            assert pss.shape == (127,)
            assert np.all(np.isin(pss, (-1, 1)))
            assert np.array_equal(pss, pss_reference[nid2])

        for nid1 in range(336):
            for nid2 in range(3):
                sss = sequences.generate_sss(nid1, nid2)
                assert sss.shape == (127,)
                assert np.all(np.isin(sss, (-1, 1)))
                assert np.array_equal(sss, sss_reference[nid1][nid2])
                assert sequences.pci_from_ids(nid1, nid2) == 3 * nid1 + nid2


def test_pci_covers_all_1008_values():
    pci_values = {
        sequences.pci_from_ids(nid1, nid2)
        for nid1 in range(336)
        for nid2 in range(3)
    }
    assert pci_values == set(range(1008))
