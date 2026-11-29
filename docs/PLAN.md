# 5G NR UAV Synchronization Implementation Plan

## Goal and scope

Build a reproducible Python simulation of initial cell synchronization on a UAV link. Compare A0, A1, and A2 on the same received samples and measure PSS timing, SSS detection, PCI, CFO, and processing cost. Deliver the package, experiment configurations, replayable measurements, a notebook, a Vietnamese report and slides, and a short live demo.

The simulation covers PSS/SSS, CP-OFDM, AWGN, multipath, and burst-constant Doppler and oscillator CFO. Full PBCH/MIB decoding, SDR, RRC, handover, multi-cell scenarios, 3D ray tracing, massive MIMO, and deep learning require owner approval.

## Sources and discrepancies

| ID | Source | Use in this plan |
|---|---|---|
| Guidance | Workspace `DOC/Dinh_huong_DA_Thiet_ke_1_Dong_bo_5G_NR_UAV_Doppler.pdf`, version 1.0, 12 pages | Governs equations, scope, minimum evidence, gates, rubric, and deliverables. Section 7.2 defines the eight stage gates. Appendix B defines five final checks with a separate numbering scheme. |
| Companion material | Same-stem `.md`, `.docx`, and `.pptx` in workspace `DOC/`, and `DOC/5GNR-AUV-SYNC-POSTER.png` | The Markdown export omits parts of the equations. Use the PDF equations. The slide deck informs SNR90 and the presentation sequence. The poster's velocity plot overstates Doppler. At 150 km/h and zero degrees, Eq. 1 gives 486.45 Hz at 3.5 GHz and 3,891.58 Hz at 28 GHz. Generate new figures from scripts. Figures 2 and 4 in the guidance are illustrative. |
| Repository | [README](../README.md), [package metadata](../pyproject.toml), [requirements](../requirements.txt), [sequence code](../src/nr_sync/sequences.py), [tests](../tests/test_module_structure.py), and [G2 demo](../experiments/demo_noiseless.py) | Reuse the existing package and entry points. The current suite passed all five tests. The README's C3 wording conflicts with the PDF's waveform requirement. Use full ID coverage for C1 and 100 separate receiver trials for C3. |
| Experiment scaffold | [Sweep runner](../experiments/run_sweep.py), [sample YAML](../experiments/sweep_config.yaml), [exploration notebook](../notebooks/01_exploration.ipynb), and local ignored G2 outputs | Preserve CLI compatibility and use the old notebook and figures as sequence-stage examples. Add a separate results notebook. |
| Release brief | Owner's `plan.txt` and follow-up decisions | Specifies the approval gate, PR sequence, testing policy, Make commands, and owner-operated publication. |

There is a suspected common error in the sequence implementation and its independent reference. A diagnostic transcription using the seed at index zero and a non-interleaved SSS product differed from the existing PSS `(0)` at 64 positions and SSS `(0,0)` at 61 positions. These observations identify what to verify against the primary standard. The earlier fingerprints share the existing formulas and do not establish conformance.

## Architecture and model decisions

| Decision | Options considered and recommendation | Sources |
|---|---|---|
| Environment | Retain the `src` package and CLI. Use a reproducible CPython 3.12.3 virtual environment rather than inheriting the system's Python packages. Pin NumPy 2.5.3, SciPy 1.18.1, Matplotlib 3.11.2, pytest 7.4.4 and PyYAML 6.0.3. Lock transitive and build dependencies for the reference environment. Retain Jupyter as an optional notebook workflow. Use CSV, NPZ and JSON so reporting needs no pandas dependency. | Repository, Guidance §5. |
| Sequence construction | Verify seed indexing, recurrence, SSS product and shifts, and resource mapping against TS 38.211 V17.8.0 §§7.4.2–7.4.3. Replace shared assumptions with an independently transcribed reference and independently derived fingerprints. Check m-sequence properties and expected nonzero cross-correlation, three PSS, 336 SSS candidates per NID2, and all 1,008 PCIs. Sequence formulas and RE mapping are **[uncertain]** pending the local primary copy. | Sequence code, tests, Guidance §§3 and 8. |
| Waveform | Use a PSS/SSS-only four-symbol SSB model instead of a full broadcast waveform. Use a 240-subcarrier resource grid within a 512-point unitary FFT, a 36-sample fixed CP, and 15, 30, or 60 kHz SCS. Populate the PSS and SSS at the standard locations and zero-fill unused resources. Document the fixed CP as a simulation simplification. | `ofdm.py`, Guidance §§2 and 5. |
| Doppler and PDP | Choose static taps and common, constant CFO per burst over trajectory-based or per-tap Doppler. Use `f_d = (v_mps / 299792458) * fc_hz * cos(theta_rad)`, `f_osc = ppm * 1e-6 * fc_hz`, and `epsilon = (f_d + f_osc) / scs_hz`. Positive CFO advances phase by `2*pi*f*n/fs`; compensation subtracts it. Use TR 38.901 V17.0.0 TDL-A at 100 ns RMS delay spread. Round physical delays to samples, combine coincident tap powers, and normalize expected total power. The source PDP table is **[uncertain]** pending the local primary copy. | `channel.py`, Guidance Eqs. 1–4, §§6 and 9. |
| SNR | Define received SNR per useful PSS/SSS time sample. This keeps CP, guard padding, and unused symbols from setting the noise level. Measure noiseless post-channel power `P_s` over useful windows. Add circular complex Gaussian noise across the full capture, with each real component having standard deviation `sqrt(P_s * 10**(-snr_db/10) / 2)`. Keep per-RE SNR out of KPI labels. | `channel.py`, Guidance §§3.2 and 5.1. |
| Coarse CFO | Compare a PSS grid, sliding CP with alias resolution, and a partial-PSS phase estimate. The owner selected the grid because a CP estimator alone aliases at `+/-SCS/2` and the 3.5 GHz requirement reaches `+/-17,986.45 Hz`. Evaluate normalized PSS scores over all three templates and timing candidates. Use spacing `SCS/2` and endpoints rounded outward from each cohort's maximum absolute CFO. At 15 kHz SCS the grid spans `+/-22.5 kHz` at 3.5 GHz and `+/-150 kHz` for the 28 GHz stress cohort. Use the winning frequency for compensation and then run the shared PSS detector. The grid's capture range follows its endpoints and has no phase lag. | Owner decision, `synchronizer.py`, Guidance §§3.5 and 4. |
| Fine CFO | Use timed CP correlation to refine the grid estimate with a phase slope. The CP repeats after `D = N_fft` samples. Its longer baseline relative to a short-PSS phase estimator improves frequency sensitivity and limits unambiguous residual capture to `+/-1/(2*D*T_s)`, or `+/-SCS/2`. Sum CP/tail products for the timed PSS and SSS symbols after dropping the first quarter of each CP. Apply the estimate before SSS. Use coarse-only compensation when PSS rejects or the fine estimate is unavailable. | `synchronizer.py`, Guidance Eqs. 8–9. |
| Timing | Use the first-arrival useful PSS start and a `+/-1` sample detection tolerance. The strongest tap can place the maximum correlation later, so record strongest-path error as a diagnostic. Use exact timing for ideal C3 trials. Draw burst start uniformly from `0..511` and size the capture for all candidate windows and the modeled tail. | Owner decision, Guidance §§6 and 9. |
| SSS and decisions | Use noncoherent normalized SSS correlation over the 336 candidates for the detected NID2. A coherent PSS-based channel estimate is an alternative that needs additional timing and CFO validation. Calibrate a common PSS threshold per receiver configuration from the 99th percentile of the per-capture maximum across schemes on noise-only data. Calibrate SSS likewise on PSS-only captures that pass PSS, using the available scheme scores. Freeze thresholds and record calibration/test seeds and denominators. | `synchronizer.py`, Guidance §§4.2, 6 and 9. |

## Interfaces and recorded data

- Keep `generate_pss`, `generate_sss`, `pci_from_ids`, and `detect_a0`, `detect_a1`, `detect_a2` as public entry points. Use a shared receiver config and result. Return the PSS timing candidate, scores, acceptance flags, accepted IDs and PCI when available, and coarse, residual, and applied CFO. A0 records zero applied CFO. Start with complex128 for waveform, channel, and estimator calculations.
- A0 runs PSS then SSS. A1 applies coarse CFO before the same PSS/SSS detection. A2 uses the same coarse and PSS stages as A1, refines CFO, then runs SSS. Use the same waveform, thresholds, search window, and tie rules for every scheme. Resolve equal PSS scores in increasing timing and NID2 order and equal coarse scores by smaller absolute CFO then smaller signed CFO.
- Keep `run_sweep.py --config --output-dir --seed --no-resume`. Use YAML for explicit axes, trial counts, channel parameters, receiver settings, and calibration and test seeds. Resolve paths relative to the repository or the named output directory. Use distinct deterministic streams for IDs/timing, taps, noise, calibration, and bootstrap. Generate the received samples once per trial and share them across all schemes.
- Keep batch rows keyed by point, realization ID, and scheme. Save truth and estimates, decisions, timing and CFO errors, phase and Doppler settings, and per-scheme runtime. Write validated batch files atomically. Record config and commit fingerprints, versions, hardware and timestamps. Resume matching runs without duplicate rows. Treat wall-clock fields as diagnostic in deterministic replay checks.
- For signal-present trials, count correct accepted PSS as the correct NID2 and timing within tolerance. Count SSS success as accepted SSS with the correct NID1. Count correct accepted PCI from both correct IDs. Use all injected bursts as probability denominators. Report PSS/PCI false alarms per noise-only trial and SSS false alarms per PSS acceptance on PSS-only data. Report timing RMSE with detection coverage and CFO error against total injected CFO. Report undefined metrics with their sample counts.

## Make commands

Add `Makefile` at the Git root in `feat/01-environment`. Use GNU Make, phony command targets, `.venv/bin/python`, and explicit setup. Keep generated artifacts under ignored `results/` by default. Each recipe propagates failures and reports `make setup` when it needs a missing environment. Add targets alongside the workflow each target runs.

| Command | Behavior |
|---|---|
| `make` or `make help` | List available targets and overrides. Run without a virtual environment. |
| `make setup` | Use `PYTHON_BOOTSTRAP=python3.12` unless overridden. Check for CPython 3.12.3, create or reuse the matching `.venv`, install the lock, and install the package editable using the locked build tools. Package installation may access the network. |
| `make test` | Run `pytest -q`. `TESTS` accepts selected files or test nodes. |
| `make lint` | Run `python -m tabnanny src experiments tests` and `git diff --check` for unstaged and staged changes. |
| `make demo` | Run the G2 sequence demo in a separate generated output directory. `STAGE` selects a shipped stage of `python -m experiments.demo_sync`. |
| `make smoke` | Run the smoke sweep, then reproduce its Pd-vs-SNR figure. Default `SMOKE_DIR=results/smoke`. Ship with `test/smoke`. |
| `make full` | Run or resume the full sweep. Defaults are `CONFIG=configs/full.yaml` and `RESULTS_DIR=results/full`. An individual study config can override both. |
| `make figures` | Rebuild figures and tables from completed results. Use the same `CONFIG` and `RESULTS_DIR` defaults as `make full`. |

## Feature branches and acceptance

Run commands from the Git root. The commands in the demo column are intentionally runnable after that branch lands. Each PR carries only the targeted tests listed in its acceptance cell.

| Branch | Scope and files | Single demo command | Binary acceptance and targeted tests | Risk and gates |
|---|---|---|---|---|
| `feat/01-environment` | `pyproject.toml`, `requirements.txt`, `requirements.lock`, `Makefile`, `README.md` | `make demo` | `make setup` works on a clean checkout. Help, targeted pytest, lint, and the G2 demo run through Make. | System packages leaking into the venv. G1 |
| `feat/02-sequences` | `sequences.py`, `test_module_structure.py`, `demo_noiseless.py`, README evidence wording | `make demo` | Primary vectors, sequence properties, invalid IDs, and full PCI coverage all pass. Correct reference expectations only with primary-source evidence. | Shared reference errors. C1/G2 |
| `feat/03-ofdm` | `ofdm.py`, `tests/test_ofdm.py`, OFDM demo stage in `experiments/demo_sync.py` | `make demo STAGE=ofdm` | Relative double-precision round-trip error below `1e-10`. Check PSS/SSS placement and CP boundaries. | FFT-bin and CP offsets. C2/G3 |
| `feat/04-awgn` | `channel.py`, `tests/test_channel.py`, AWGN demo | `make demo STAGE=awgn` | Seeded measured SNR within 0.25 dB and noiseless samples bitwise unchanged. | Guard samples biasing the power estimate. G3 |
| `feat/05-uav-channel` | `channel.py`, TDL-A YAML, channel tests and demo | `make demo STAGE=channel` | Test modeled delays, positive and negative phase slopes, and single-path Doppler relative error below 1%. | Delay quantization and tap collisions. C4/G4 |
| `feat/06-a0` | `synchronizer.py`, `tests/test_synchronizer.py`, A0 demo | `make demo STAGE=a0` | Recover exact timing, NID2, NID1, and PCI in a seeded noiseless case. | False peaks can still yield candidate IDs. G5 |
| `feat/07-a1` | Coarse grid in `synchronizer.py`, targeted estimator test and A1 demo | `make demo STAGE=a1` | Recover timing and PCI with a known signed CFO beyond `+/-SCS/2`. | Wrong grid bin at low SNR. G5 |
| `feat/08-a2` | CP fine estimator, residual test and A2 demo | `make demo STAGE=a2` | Verify residual sign and exact timing, PSS, SSS, and PCI in all three schemes for 100 seeded noiseless bursts covering the three SCS values. | Fine estimator CP contamination. C3/G6 |
| `feat/09-metrics` | `metrics.py`, `tests/test_metrics.py`, metrics demo | `make demo STAGE=metrics` | Check event counts, RMSE, Wilson and paired intervals, and empty subsets against small hand-worked cases. | Conditional denominators hiding misses. C6/C8 |
| `feat/10-sweep` | `experiments/run_sweep.py`, calibration, `configs/smoke.yaml`, checkpoint test | `python -m experiments.run_sweep --config configs/smoke.yaml --output-dir results/smoke` | Emit thresholds, paired raw rows and metadata. An interrupted/resumed run matches a fresh run numerically and contains no duplicates. | Calibration leakage and stale checkpoints. C6/G6 |
| `test/smoke` | `experiments/reproduce.py`, `tests/test_smoke.py`, `Makefile` | `make smoke` | A clean checkout runs one end-to-end test and regenerates a Pd-vs-SNR figure in under 120 seconds after installation. Check the run-to-figure path. Large studies and fixed-seed regression use their own PRs. | Cold startup and plot time. C9 |
| `test/regression` | `tests/test_regression.py`, small fixed-seed fixture | `make test TESTS=tests/test_regression.py` | Match frozen paired outputs for A0–A2 and checkpoint replay. Check stable numerical fields. Wall-clock data and boundary cases use separate checks. | Floating-point portability. C1/C3/C6 |
| `test/edge-cases` | `tests/test_edges.py` | `make test TESTS=tests/test_edges.py` | Cover SNR extremes, coarse/fine CFO capture edges, both timing-window boundaries, maximum tap delay, zero Doppler and 90/180 degrees. Statistical behavior is covered by the studies. | Phase wrapping and array bounds. C3/C4 |
| `feat/11-full-studies` | `configs/full.yaml`, per-output YAML, experiment ablations, profiling, `Makefile` | `make full` | Each main point has at least 1,000 paired trials. Record independent seed checks, profiling data, and C5/C7 outcomes. | Runtime and inconclusive effects. C5–C8/G3/G5–G7 |
| `feat/12-results` | `reproduce.py`, measured sample, new results notebook, `Makefile` | `make figures` | Generate the required plots and tables with provenance. Run the new notebook top-to-bottom. | Missing inputs and unbracketed contour. C8–C10/G7 |
| `feat/13-report` | `docs/report/`, English reproduction instructions | `make smoke` | An independent clean run regenerates the figure. The Vietnamese report links claims to run IDs, summarizes failures and limits, and completes the rubric evidence. | Unsupported extrapolation. C9/C10/G8 |
| `feat/14-slides-demo` | `docs/demo/`, Vietnamese slides and demo instructions | `make smoke` | Rehearse an 8–12 minute presentation with a successful short live run. Cite generated data and use the slide deck as a presentation reference. | Live timing variance. C9/C10/G8 |

## Experiments and evidence

- Sequence studies in this order: noiseless verification, AWGN baseline, static CFO, UAV Doppler, multipath, ablation, profiling, then seed robustness. Set full main points to 1,000 paired trials. Smoke uses three SNRs with 16 paired trials each and small independent calibration sets. Use 20,000 full calibration captures per null type and receiver configuration. Retain calibration settings and realized sample counts.
- Use focused slices covering 3.5 GHz, 15/30/60 kHz SCS, 0/30/60/100/150 km/h, angles 0/45/90/180 degrees, SNR from -15 to 20 dB in 5 dB steps, oscillator offset 0/±0.5/±1/±5 ppm, AWGN and TDL-A. For the velocity comparison, use 3.5 and 28 GHz with zero oscillator offset and identical receiver settings. Label the comparison a baseband stress study. Ablate no fine CFO, half/double grid spacing, and half/full CP observation length using the same paired realizations.
- Record configs for each figure and table. Generate Pd(PSS), Pd(SSS), and correct PCI versus SNR for all schemes. Generate CFO RMSE in Hz and normalized units versus SNR and normalized Doppler, timing RMSE and ±1 sample timing success, and the A2 PSS SNR–Doppler heatmap. Show the 0.90 contour when bracketed and document when the measured grid does not bracket it. Report SNR90, the carrier/velocity comparison, and failure cases with suspected causes. Include runtime median and p95, memory, hardware, and trial counts from a fixed reference machine.
- Use Wilson 95% intervals for probabilities and 2,000 seeded paired bootstrap resamples for scheme differences. Preserve pairing across schemes in resampling. Report uncertainties, coverage for conditional RMSE, and whether findings persist across the independent seed run.
- For C5, require no statistically supported decrease between adjacent AWGN SNR points. For C7, predeclare a comparison region at 28 GHz, 15 kHz SCS, zero oscillator offset, 100/150 km/h, 0/180 degrees, and -5/0/5 dB. Require a paired 95% interval supporting higher PCI success or lower CFO RMSE for A2 versus A0. Record regions without improvement and mark C7 unmet if evidence falls short. Changes to approved thresholds or designs require owner approval before running full experiments.
- C1, C3, and C9 are hard locks. Keep an evidence ledger for the 100-point rubric in Guidance §8.2 and five Appendix B checks. Use run manifests, logs, figures, and fixed-seed evidence. Produce figures from measured or simulated data and preserve pre-existing notes, figures, notebook, and guidance. Never hand-edit results or tune individual points.

## Branch and PR workflow

1. Phase 1 uses branch `docs/plan` and contains only this plan and its PR description. The owner publishes the branch and opens the plan PR. Stop until the owner replies exactly `APPROVED PLAN`.
2. For each Phase 2 branch, confirm the previous PR merged and the owner synced `main`. Create the specified branch from that `main`, and implement its scope with targeted tests.
3. Run `make test TESTS=...`, `make lint`, and the listed demo. Keep actual command output in the PR and verify the branch's acceptance checks from a clean checkout. Fix the cause of any failure.
4. Make small conventional commits. Review the full diff against the checklist below and document findings and fixes. Prepare `pr/<branch>.md` with the command `git push -u origin <branch>` and a GitHub compare URL for the owner. The owner handles remote operations and merges. Never push to `main`, force-push, rewrite history, or delete branches.
5. Report the branch, PR link or publication command, verification output, and open risks. End with `Waiting for merge.` Start the next branch after the owner's signal and confirmation that the preceding PR merged. Use `fix/<slug>` and a targeted regression for a bug found after merge.

### PR description template

```markdown
## Summary
## Included changes and scope
## How to run
## Test and demo output
## Evidence and acceptance criteria
## Self-review findings and fixes
## Remaining limitations and risks
## C1–C10 and G1–G8 checklist
```

Each dedicated test PR records the scenarios it covers and where the remaining evidence is checked.

### Self-review checklist

- [ ] Check Hz, rad/sample, sample/s, ppm, and the factor of `2*pi`.
- [ ] Check signed Doppler, the CFO compensation sign, SNR definition and noise scaling.
- [ ] Check timing windows, CP/tail pairs, FFT indices, and normalization.
- [ ] Check independent seeds, paired realization IDs, deterministic replay, and dtype/precision.
- [ ] Check relative paths, secrets, cross-feature dependencies, edge cases, and runtime.
- [ ] Review actual test and demo outputs, report remaining limitations, and map evidence to the guidance criteria.

## Open question and default

Can the owner provide local copies of TS 38.211 V17.8.0 and TR 38.901 V17.0.0? Keep C1 and the affected PDP verification **[uncertain]** until those copies can be inspected. The environment and plan review can proceed while the references are supplied.
