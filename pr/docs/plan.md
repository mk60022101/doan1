# Plan 5G NR UAV synchronization experiments

## Summary

Define the implementation and verification sequence for the UAV Doppler synchronization simulator, including the Makefile command interface, the paired A0–A2 comparison, and reproducible experiment outputs.

## Included changes and scope

The branch adds the implementation plan in `docs/PLAN.md` and this PR description. Phase 2 begins after the owner replies exactly `APPROVED PLAN`.

## How to review

```bash
git diff --check main...docs/plan
git diff --stat main...docs/plan
git diff main...docs/plan -- docs/PLAN.md
```

## Test and demo output

Planning baseline from `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider`:

```text
5 passed in 24.83s
```

That output covers the existing tests. Runtime tests for the new features are assigned to their own PRs.

## Evidence and acceptance criteria

The plan draws on all 12 pages of the guidance PDF and maps each feature to the relevant criteria and stage gates. It specifies clean-checkout Make commands, the under-two-minute smoke check, and evidence requirements for all three hard locks.

## Self-review findings and fixes

- The existing generators and tests share sequence construction assumptions. The plan requires primary-source verification and independently derived vectors before C1 sign-off.
- The current demo checks the sequence layer. The plan requires 100 separate waveform trials for C3.
- The plan distinguishes §7.2 gates G1–G8 from the Appendix B checks, and requires newly generated figures for experiment evidence.

## Remaining limitations and risks

Official local copies of TS 38.211 V17.8.0 and TR 38.901 V17.0.0 are needed to verify the sequence and channel references.

## C1–C10 and G1–G8 checklist

- [x] G1 planning scope, architecture, experiment matrix, and repository workflow specified.
- [x] C1–C10 and G2–G8 assigned to feature PRs and measured acceptance evidence.
- [ ] Owner reviews and approves Phase 2.

## Owner publication

Run `git push -u origin docs/plan` and open the [GitHub compare page](https://github.com/mk60022101/doan1/compare/main...docs%2Fplan?expand=1).
