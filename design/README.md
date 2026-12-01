# Commuting groups in Sabre routing — design & validation package

Supporting documents for the change "Sabre: route groups of commuting gates in any order, in 1 of 32 routing trials".

The PR is the standalone variant: one commit, `30bae05765`, on Qiskit main `1298f960b7`, branch
`sabre-commuting-groups-on-main`. The same commit on top of the wait-time Sabre PR (`1056668b7`) is branch
`sabre-commuting-groups` (`9b50b12d29`); its numbers are reported second. This `design/` folder is the docs companion.

| Artifact | File |
|---|---|
| **Presentation** (explains the change) | [`sabre-commuting-groups.pdf`](sabre-commuting-groups.pdf) — mechanism walkthrough with a worked example, 9 slides (source: [`change-deck.html`](change-deck.html)) |
| **PR body** | [`PR_BODY.md`](PR_BODY.md) |
| **Issue draft** | [`ISSUE.md`](ISSUE.md) |
| **Validation report** (benchmark) | [`validation-report.md`](validation-report.md) — every benchpress-compare and timing number, per family, regressions, tests, ablation, caveats |
| **Validation report** (unitary equivalence) | [`unitary-validation-report.md`](unitary-validation-report.md) — PASS: SabreSwap 21,280/21,280 routings equivalent, 1,914 of them with reordered gates; transpile O2/O3 1,216/1,216 equivalent (5 only up to a global phase; main's own build: 46); 2,048/2,048 already-mapped circuits returned unchanged. Main's build, same script: [`unitary-validation-base-report.md`](unitary-validation-base-report.md) |
| **Validation scripts** | [`validate.sh`](validate.sh) (benchpress-compare full runs and timing runs) · [`run_validation.py`](run_validation.py) (standalone unitary-equivalence check) |
| Benchmark deck (results) | [`sabre-commuting-groups-results.pdf`](sabre-commuting-groups-results.pdf) — the numbers, separate from the mechanism presentation, 8 slides (source: [`benchmark-deck.html`](benchmark-deck.html)) |
| This index | `README.md` |

## One-line result

Against main, on the benchpress-compare full profile (142 circuits, 852 cases), routing groups of commuting gates in
any order in 1 of 32 routing trials lowers two-qubit depth **3.06%** (D2 0.9694) and two-qubit gate count 0.68%
(N2 0.9932). Most of the depth gain is in spin/lattice simulation (F6, D2 0.8210). Compile time against main:
1.017 (+1.7%). See the validation report for per-family numbers, regressions and caveats.

## What's here vs. the full picture

- All headline numbers are from benchpress-compare main (`e56bafe`), profile `full`: 142 weighted circuits × 3
  targets (square, heavy-hex, fake_torino) × levels 2 and 3 = 852 cases, 3 seeds, master seed 20261109. Every run
  completed 5292/5292 observations.
- On the wait-time PR the same commit gives D2 0.9684 and N2 0.9898. The two changes stack: wait-time PR + this
  change against main is D2 0.7412.
- The ablation of EAT run 3's four changes used the run's own harness (benchpress-compare `19aa512e7`). The EAT run
  itself is written up separately; this package covers the one commit.
- The change is large for what it does (+664 code lines). Two smaller rewrites were measured and not chosen; see
  "Size" in `PR_BODY.md`.
