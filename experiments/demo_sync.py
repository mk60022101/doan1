"""Demos for OFDM, noiseless A0, AWGN, the UAV channel, and A1."""

import argparse
import csv
from dataclasses import asdict, replace
import json
from pathlib import Path

import matplotlib
import numpy as np
from scipy.stats import binomtest
import yaml

from nr_sync import channel, ofdm, sequences
from nr_sync.channel import add_awgn
from nr_sync.synchronizer import A0Config, detect_a0, detect_a1

matplotlib.use("Agg")
import matplotlib.pyplot as plt


SYMBOL_SAMPLES = ofdm.N_FFT + ofdm.CP_LENGTH
BURST_SAMPLES = ofdm.SSB_SYMBOLS * SYMBOL_SAMPLES
SSB_POWER = (ofdm.SYNC_SUBCARRIERS.stop - ofdm.SYNC_SUBCARRIERS.start) / ofdm.N_FFT
SNR_POINTS_DB = tuple(range(-15, 21, 5))
TIMING_TOLERANCE = 1
NULL_QUANTILE = 0.99
SSS_NULL_SNR_DB = 0.0


def _capture(nid1, nid2, start, phase, config, *, pss_only=False):
    grid = ofdm.create_ssb_grid(nid1, nid2)
    if pss_only:
        grid[ofdm.SSS_SYMBOL] = 0
    waveform = ofdm.ofdm_modulate(grid) * np.exp(1j * phase)
    return np.pad(waveform, (start, config.max_burst_start - start))


def _truth(rng, config):
    return (
        int(rng.integers(336)), int(rng.integers(3)),
        int(rng.integers(config.max_burst_start + 1)), rng.uniform(-np.pi, np.pi),
    )


def _write_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def _write_ofdm_report(output_dir, seed):
    rng = np.random.default_rng(seed)
    rows = []
    for scs_hz in ofdm.SCS_VALUES_HZ:
        config = A0Config(scs_hz=scs_hz)
        grid = ofdm.create_ssb_grid(*_truth(rng, config)[:2])
        recovered = ofdm.ofdm_demodulate(ofdm.ofdm_modulate(grid))
        error = float(np.linalg.norm(recovered - grid) / np.linalg.norm(grid))
        if error >= 1e-10:
            raise RuntimeError(f"C2 round trip exceeded tolerance at {scs_hz} Hz: {error}")
        counts = dict(pss=0, sss=0, pci=0, timing=0)
        for trial in range(36):
            nid1, nid2, start, phase = _truth(rng, config)
            if trial < 2:
                start = (0, config.max_burst_start)[trial]
            result = detect_a0(_capture(nid1, nid2, start, phase, config), config)
            counts["pss"] += result.nid2 == nid2
            counts["sss"] += result.nid1 == nid1
            counts["pci"] += result.pci == 3 * nid1 + nid2
            counts["timing"] += result.timing == start + ofdm.CP_LENGTH
        if any(count != 36 for count in counts.values()):
            raise RuntimeError(f"A0 noiseless verification failed at {scs_hz} Hz: {counts}")
        rows.append(dict(
            scs_hz=scs_hz, sample_rate_hz=ofdm.sample_rate_hz(scs_hz),
            relative_error=error, trials=36, correct=counts,
        ))
        print(f"{scs_hz / 1000:g} kHz SCS | C2 error {error:.3e} | A0 PSS/SSS/PCI/timing each 36/36")
    _write_json(output_dir / "g3_ofdm.json", dict(
        seed=seed, n_fft=ofdm.N_FFT, cp_length=ofdm.CP_LENGTH, by_scs=rows,
    ))
    print("A0 noiseless verification: 108/108 exact timing and cell identities")


def _calibrate(config, trials, pss_noise, sss_truth, sss_noise):
    silent = np.zeros(BURST_SAMPLES + config.max_burst_start, dtype=np.complex128)
    pss_null_config = replace(config, pss_threshold=1.0)
    pss_scores = [
        detect_a0(
            add_awgn(silent, 0.0, pss_noise, reference_power=SSB_POWER),
            pss_null_config,
        ).pss_score
        for _ in range(trials)
    ]
    config = replace(config, pss_threshold=float(np.quantile(pss_scores, NULL_QUANTILE)))
    sss_scores = []
    for _ in range(trials):
        clean = _capture(*_truth(sss_truth, config), config, pss_only=True)
        noisy = add_awgn(clean, SSS_NULL_SNR_DB, sss_noise, reference_power=SSB_POWER)
        result = detect_a0(noisy, config)
        if result.pss_accepted:
            sss_scores.append(result.sss_score)
    if not sss_scores:
        raise RuntimeError("No PSS-only captures passed PSS calibration")
    config = replace(config, sss_threshold=float(np.quantile(sss_scores, NULL_QUANTILE)))
    return config, len(sss_scores)


def _measure_point(config, snr_db, trials, truth_rng, noise_rng):
    counts = dict(pss=0, sss=0, pci=0)
    noise_energy = 0.0
    for _ in range(trials):
        nid1, nid2, start, phase = _truth(truth_rng, config)
        clean = _capture(nid1, nid2, start, phase, config)
        noisy = add_awgn(clean, snr_db, noise_rng, reference_power=SSB_POWER)
        noise = noisy - clean
        noise_energy += np.vdot(noise, noise).real
        result = detect_a0(noisy, config)
        timing_error = abs(result.timing - (start + ofdm.CP_LENGTH))
        pss_correct = result.nid2 == nid2 and timing_error <= TIMING_TOLERANCE
        sss_correct = result.nid1 == nid1
        counts["pss"] += pss_correct
        counts["sss"] += sss_correct
        counts["pci"] += result.pci == 3 * nid1 + nid2

    mean_noise_power = noise_energy / (trials * (BURST_SAMPLES + config.max_burst_start))
    measured_snr_db = float(10 * np.log10(SSB_POWER / mean_noise_power))
    row = dict(snr_db=snr_db, measured_snr_db=measured_snr_db, trials=trials)
    for measure, count in counts.items():
        interval = binomtest(count, trials).proportion_ci(0.95, method="wilson")
        row.update({
            f"{measure}_correct": count,
            f"pd_{measure}": count / trials,
            f"pd_{measure}_ci_low": interval.low,
            f"pd_{measure}_ci_high": interval.high,
        })
    return row


def _write_awgn_plot(path, rows, scs_hz):
    figure, axis = plt.subplots(figsize=(8, 4.8), layout="constrained")
    x = [row["snr_db"] for row in rows]
    for measure, label, color, marker, style in (
        ("pss", "Correct PSS and timing", "#136e65", "o", "-"),
        ("sss", "Correct SSS", "#aa5016", "s", "--"),
        ("pci", "Correct PCI", "#355faf", "x", ":"),
    ):
        key = f"pd_{measure}"
        axis.plot(x, [row[key] for row in rows], color=color, marker=marker, ls=style, label=label)
        axis.fill_between(
            x, [row[f"{key}_ci_low"] for row in rows],
            [row[f"{key}_ci_high"] for row in rows], color=color, alpha=0.12,
        )
    axis.set(
        title=f"A0 in AWGN, CFO = 0 Hz, SCS = {scs_hz / 1000:g} kHz",
        xlabel="SNR per useful PSS/SSS time sample (dB)",
        ylabel="Detection probability", ylim=(-0.02, 1.04), xticks=x,
    )
    axis.grid(alpha=0.25)
    axis.legend(loc="lower right", title="95% Wilson intervals")
    figure.savefig(path, dpi=160)
    plt.close(figure)


def _write_awgn_report(args):
    stream_names = ("pss_null_noise", "sss_null_truth", "sss_null_noise", "trial_truth", "trial_noise")
    streams = np.random.SeedSequence(args.seed).spawn(len(stream_names))
    generators = [np.random.default_rng(stream) for stream in streams]
    config, sss_null_count = _calibrate(A0Config(scs_hz=args.scs_hz), args.calibration_trials, *generators[:3])
    rows = []
    for snr in sorted(args.snr_db):
        row = _measure_point(config, snr, args.trials, *generators[3:])
        rows.append(row)
        print(
            f"{snr:>5g} dB | measured {row['measured_snr_db']:>7.3f} dB | "
            f"PSS {row['pss_correct']:>4}/{args.trials} | "
            f"SSS {row['sss_correct']:>4}/{args.trials} | PCI {row['pci_correct']:>4}/{args.trials}"
        )

    _write_json(args.output_dir / "g3_awgn.json", dict(
        receiver="A0", cfo_hz=0, scs_hz=config.scs_hz,
        sample_rate_hz=ofdm.sample_rate_hz(config.scs_hz),
        n_fft=ofdm.N_FFT, cp_length=ofdm.CP_LENGTH,
        snr_reference="mean power per useful PSS/SSS time sample", reference_power=SSB_POWER,
        max_burst_start=config.max_burst_start, timing_tolerance_samples=TIMING_TOLERANCE,
        seed=args.seed,
        rng_spawn_keys=dict(zip(stream_names, (stream.spawn_key for stream in streams))),
        quantile=NULL_QUANTILE, calibration_trials_per_null=args.calibration_trials,
        sss_null_snr_db=SSS_NULL_SNR_DB, sss_null_pss_acceptances=sss_null_count,
        pss_threshold=config.pss_threshold, sss_threshold=config.sss_threshold,
        results=rows,
    ))
    with (args.output_dir / "g3_awgn.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=tuple(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    _write_awgn_plot(args.output_dir / "g3_awgn.png", rows, config.scs_hz)
    print(f"Frozen thresholds | PSS {config.pss_threshold:.6f} | SSS {config.sss_threshold:.6f}")
    print(f"Maximum measured SNR error: {max(abs(row['measured_snr_db'] - row['snr_db']) for row in rows):.3f} dB")


def _phase_slope_hz(samples, sample_rate_hz):
    adjacent_product = np.vdot(samples[:-1], samples[1:])
    return float(np.angle(adjacent_product) * sample_rate_hz / (2 * np.pi))


def _write_channel_report(args):
    profile_path = Path(__file__).resolve().parents[1] / "configs" / "tdl_a.yaml"
    profile = yaml.safe_load(profile_path.read_text(encoding="utf-8"))
    normalized_delays, powers_db = zip(*profile["taps"])
    rng = np.random.default_rng(args.seed)
    tdl_rows = []
    for scs_hz in ofdm.SCS_VALUES_HZ:
        sample_rate_hz = ofdm.sample_rate_hz(scs_hz)
        delays, powers = channel.quantize_pdp(
            normalized_delays, powers_db, profile["rms_delay_spread_ns"], sample_rate_hz,
        )
        taps = channel.draw_taps(powers, rng)
        response = channel.apply_multipath([1], taps, delays)
        observed = np.flatnonzero(response)
        if not np.array_equal(observed, delays) or not np.array_equal(response[delays], taps):
            raise RuntimeError(f"TDL-A impulse response failed at {scs_hz} Hz SCS")
        tdl_rows.append(dict(
            scs_hz=scs_hz, sample_rate_hz=sample_rate_hz, delays_samples=observed.tolist(),
            powers_linear=powers.tolist(), realized_powers_linear=(np.abs(response[observed]) ** 2).tolist(),
        ))
        print(f"{scs_hz / 1000:g} kHz SCS | TDL-A {delays.size} delay bins | maximum {delays[-1]} samples")

    carrier_hz = 3.5e9
    speed_mps = 150 / 3.6
    sample_rate_hz = ofdm.sample_rate_hz(args.scs_hz)
    single_path = channel.apply_multipath(np.ones(ofdm.N_FFT), [0.5 + 0.5j], [0])
    doppler_rows = []
    for angle_deg, ppm in ((0, 5.0), (180, -5.0)):
        doppler = channel.doppler_hz(speed_mps, carrier_hz, np.deg2rad(angle_deg))
        oscillator = channel.oscillator_cfo_hz(carrier_hz, ppm)
        measured = _phase_slope_hz(channel.apply_doppler(single_path, doppler, sample_rate_hz), sample_rate_hz)
        total = doppler + oscillator
        measured_total = _phase_slope_hz(channel.apply_cfo(single_path, total, sample_rate_hz), sample_rate_hz)
        relative_error = abs((measured - doppler) / doppler)
        doppler_rows.append(dict(
            angle_deg=angle_deg, oscillator_ppm=ppm, doppler_hz=doppler, oscillator_hz=oscillator,
            total_hz=total, measured_doppler_hz=measured, measured_total_hz=measured_total,
            doppler_relative_error=relative_error,
        ))
        print(
            f"{angle_deg:>3} deg | Doppler {doppler:+.6f} Hz | measured {measured:+.6f} Hz "
            f"| total CFO {measured_total:+.6f} Hz"
        )

    max_error = max(row["doppler_relative_error"] for row in doppler_rows)
    c4_passed = max_error < 0.01
    _write_json(args.output_dir / "g4_channel.json", dict(
        seed=args.seed, profile=profile, tdl_a=tdl_rows, single_path=doppler_rows,
        carrier_hz=carrier_hz, speed_mps=speed_mps, single_path_scs_hz=args.scs_hz,
        single_path_sample_rate_hz=sample_rate_hz, max_doppler_relative_error=max_error,
        c4_passed=c4_passed,
    ))
    if not c4_passed:
        raise RuntimeError(f"C4 Doppler error {max_error:.3%} did not meet the 1% limit")
    print(f"C4 passed | maximum relative Doppler error {max_error:.3e}")


def _write_a1_report(args):
    rng = np.random.default_rng(args.seed)
    nominal_config = A0Config(scs_hz=args.scs_hz)
    sample_rate_hz = ofdm.sample_rate_hz(args.scs_hz)
    spacing_hz = args.scs_hz / 2
    speed_mps = 150 / 3.6
    nominal_hz, stress_hz = 3.5e9, 28e9
    stress_maximum_hz = (
        channel.doppler_hz(speed_mps, stress_hz, 0)
        + channel.oscillator_cfo_hz(stress_hz, 5)
    )
    stress_config = replace(nominal_config, max_abs_cfo_hz=stress_maximum_hz)
    cases = (
        (nominal_config, nominal_hz, 0.0, 0, 0),
        (nominal_config, nominal_hz, speed_mps, 0, 5),
        (nominal_config, nominal_hz, speed_mps, 180, -5),
        (stress_config, stress_hz, speed_mps, 0, 5),
        (stress_config, stress_hz, speed_mps, 180, -5),
    )
    rows = []
    for config, carrier_hz, velocity, angle_deg, oscillator_ppm in cases:
        doppler_hz = channel.doppler_hz(velocity, carrier_hz, np.deg2rad(angle_deg))
        oscillator_hz = channel.oscillator_cfo_hz(carrier_hz, oscillator_ppm)
        injected_hz = doppler_hz + oscillator_hz
        nid1, nid2, start, phase = _truth(rng, config)
        timing, pci = start + ofdm.CP_LENGTH, sequences.pci_from_ids(nid1, nid2)
        received = channel.apply_cfo(
            _capture(nid1, nid2, start, phase, config), injected_hz, sample_rate_hz,
        )
        a0 = detect_a0(received, config)
        a1 = detect_a1(received, config)
        error_hz = a1.coarse_cfo_hz - injected_hz
        passed = a1.timing == timing and a1.pci == pci and abs(error_hz) <= spacing_hz / 2
        rows.append(dict(
            carrier_hz=carrier_hz, speed_mps=velocity, angle_deg=angle_deg,
            oscillator_ppm=oscillator_ppm, doppler_hz=doppler_hz, oscillator_hz=oscillator_hz,
            grid_limit_hz=config.cfo_grid_limit_hz, injected_cfo_hz=injected_hz,
            nid1=nid1, nid2=nid2, timing=timing, pci=pci, phase_rad=phase,
            a0=asdict(a0), a1=asdict(a1), cfo_error_hz=error_hz, passed=passed,
        ))
        print(
            f"{carrier_hz / 1e9:g} GHz | CFO {injected_hz:+11.3f} Hz | "
            f"A1 {a1.coarse_cfo_hz:+11.3f} Hz | "
            f"A1 timing {a1.timing}/{timing}, PCI {a1.pci}/{pci} | "
            f"A0 timing {a0.timing}/{timing}, PCI {a0.pci}/{pci}"
        )

    passed = all(row["passed"] for row in rows)
    _write_json(args.output_dir / "g5_a1.json", dict(
        seed=args.seed, scs_hz=args.scs_hz, sample_rate_hz=sample_rate_hz,
        grid_spacing_hz=spacing_hz, g5_passed=passed, cases=rows,
    ))
    if not passed:
        raise RuntimeError("G5 did not recover timing, PCI and coarse CFO for every case")
    print(f"G5 passed | {len(rows)}/{len(rows)} exact timing and PCI with CFO within half a grid step")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("ofdm", "awgn", "channel", "a1"))
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--seed", type=int, default=20261129)
    parser.add_argument(
        "--scs-hz", type=int, choices=ofdm.SCS_VALUES_HZ,
        help="subcarrier spacing (default: 15000 for A1, 30000 otherwise)",
    )
    parser.add_argument("--calibration-trials", type=int, default=20_000)
    parser.add_argument("--trials", type=int, default=1000)
    parser.add_argument("--snr-db", type=float, nargs="+", default=SNR_POINTS_DB)
    args = parser.parse_args()
    if args.seed < 0 or min(args.trials, args.calibration_trials) <= 0:
        parser.error("seed must be nonnegative and trial counts must be positive")
    if not np.all(np.isfinite(args.snr_db)) or len(set(args.snr_db)) != len(args.snr_db):
        parser.error("SNR points must be finite and distinct")

    if args.scs_hz is None:
        args.scs_hz = 15_000 if args.stage == "a1" else 30_000
    if args.output_dir is None:
        args.output_dir = Path({"channel": "results/g4", "a1": "results/g5"}.get(args.stage, "results/g3"))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.stage == "ofdm":
        _write_ofdm_report(args.output_dir, args.seed)
    elif args.stage == "channel":
        _write_channel_report(args)
    elif args.stage == "a1":
        _write_a1_report(args)
    else:
        _write_awgn_report(args)
    print(f"Evidence written to {args.output_dir}")


if __name__ == "__main__":
    main()
