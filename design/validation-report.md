# Validation report: route groups of commuting gates in any order, in 1 of 32 routing trials

**Change:** commuting groups in `crates/transpiler/src/passes/sabre/{dag,route}.rs`, plus two tests in
`test/python/transpiler/test_sabre_swap.py`.
**PR (standalone):** branch `sabre-commuting-groups-on-main`, commit `30bae05765`, on Qiskit main `1298f960b7`.
**Stacked variant:** branch `sabre-commuting-groups`, commit `9b50b12d29`, the same commit on the wait-time Sabre PR
(`sabre-wait-time-aware-swap-scoring`, `1056668b7` = main `1298f96` + 7 commits).
**Benchmark:** benchpress-compare main (`e56bafe`), profile `full`, design `benchpress-eight-family-v1`: 142 weighted
circuits × 3 targets (square, heavy-hex, fake_torino) × levels 2 and 3 = 852 cases, 3 seeds, master seed 20261109.
Every run completed 5292/5292 observations (both arms, including the 5 zero-weight duplicate inputs), with none failed.
**Timing:** benchpress_timing from benchpress-compare main, same profile.
**Runs:** the stacked-variant runs completed 2026-11-29, the on-main run 2026-11-30.

How to read the numbers: N2 is the native two-qubit gate count and D2 the two-qubit depth. A score is the weighted
geometric mean of the per-case ratios (change / baseline); below 1 is better. "Better / same / worse" counts circuits
by the product of their case ratios.

## 1. Result: this PR vs main `1298f96`

| | Score | Change | Circuits better / same / worse |
|---|---|---|---|
| **D2** | **0.9694** | **−3.06%** | 44 / 66 / 32 |
| **N2** | **0.9932** | **−0.68%** | 40 / 68 / 34 |

| Sensitivity | Frozen weights | Equal-band weights |
|---|---|---|
| D2 | 0.9694 | 0.9747 |
| N2 | 0.9932 | 0.9927 |

Of 142 circuits, both metrics improve on 33, both regress on 23, 18 move in opposite directions, and 68 have one
metric unchanged.

## 2. Slices (this PR vs main)

| Slice | D2 | N2 | Circuits | Cases |
|---|---|---|---|---|
| Level 2 | 0.9706 | 0.9931 | 142 | 426 |
| Level 3 | 0.9683 | 0.9933 | 142 | 426 |
| square | 0.9709 | 0.9942 | 142 | 284 |
| heavy-hex | 0.9680 | 0.9925 | 142 | 284 |
| fake_torino | 0.9694 | 0.9930 | 142 | 284 |
| Width S (8–24 qubits) | 0.9729 | 0.9844 | 67 | 402 |
| Width M (25–64 qubits) | 0.9987 | 0.9993 | 42 | 252 |
| Width L (65–133 qubits) | 0.9465 | 0.9919 | 33 | 198 |

The gain is about the same on both levels and all three targets. By width it is in the S and L bands; the M band is flat.

## 3. Per family (this PR vs main)

| Family | D2 | N2 | Circuits | D2 better / same / worse |
|---|---|---|---|---|
| F1 Fourier, phase estimation and factoring | 0.9756 | 0.9894 | 7 | 4 / 1 / 2 |
| F2 Register arithmetic | 1.0012 | 1.0001 | 31 | 4 / 17 / 10 |
| F3 Boolean, oracle, hub and parity-check circuits | 0.9950 | 0.9970 | 30 | 13 / 15 / 2 |
| F4 Variational and quantum-learning circuits | 1.0018 | 1.0005 | 6 | 0 / 3 / 3 |
| F5 Combinatorial optimization | 0.9766 | 0.9875 | 26 | 9 / 8 / 9 |
| F6 Spin/lattice simulation and quantum walks | **0.8210** | 0.9717 | 17 | 8 / 7 / 2 |
| F7 Electronic and vibrational chemistry | 0.9992 | 0.9999 | 21 | 6 / 11 / 4 |
| F8 Random and Clifford circuits | 1.0000 | 1.0000 | 4 | 0 / 4 / 0 |

Family by width band (N2 / D2; – = no inputs):

| Family | S | M | L |
|---|---|---|---|
| F1 | 0.9457 / 0.8678 | 0.9993 / 1.0018 | 1.0015 / 1.0063 |
| F2 | 1.0006 / 1.0030 | 1.0000 / 1.0021 | 1.0000 / 1.0000 |
| F3 | 0.9911 / 0.9899 | 0.9957 / 0.9901 | 1.0002 / 1.0000 |
| F4 | – | 1.0010 / 1.0028 | 1.0002 / 1.0011 |
| F5 | 0.9558 / 0.9611 | 0.9971 / 0.9905 | 0.9947 / 0.9746 |
| F6 | 1.0000 / 1.0001 | 1.0000 / 0.9996 | **0.9441 / 0.6742** |
| F7 | 0.9996 / 0.9980 | 1.0000 / 0.9999 | – |
| F8 | – | 1.0000 / 1.0000 | 1.0000 / 1.0000 |

Family by target (N2 / D2):

| Family | square | heavy-hex | fake_torino |
|---|---|---|---|
| F1 | 0.9907 / 0.9801 | 0.9914 / 0.9819 | 0.9861 / 0.9649 |
| F2 | 1.0000 / 1.0008 | 1.0000 / 1.0008 | 1.0004 / 1.0021 |
| F3 | 0.9974 / 0.9934 | 0.9972 / 0.9974 | 0.9965 / 0.9941 |
| F4 | 1.0000 / 1.0000 | 1.0012 / 1.0031 | 1.0003 / 1.0021 |
| F5 | 0.9915 / 0.9869 | 0.9840 / 0.9667 | 0.9870 / 0.9764 |
| F6 | 0.9739 / 0.8210 | 0.9675 / 0.8125 | 0.9736 / 0.8297 |
| F7 | 1.0002 / 1.0000 | 0.9994 / 0.9984 | 1.0001 / 0.9991 |
| F8 | 1.0000 / 1.0000 | 1.0000 / 1.0000 | 1.0000 / 1.0000 |

## 4. Where the gain comes from (this PR vs main)

Largest circuit gains on D2 (each circuit's ratio is the geometric mean of its 6 cases):

| Family | Band | Width | Circuit | D2 | N2 |
|---|---|---|---|---|---|
| F6 | L | 91 | `H/ham_graph-2D-triag-pbc-qubitnodes_Lx-13_Ly-13_h-0.1` | 0.3248 | 0.8547 |
| F6 | L | 75 | `H/ham_graph-2D-grid-nonpbc-qubitnodes_Lx-5_Ly-15_h-3` | 0.3361 | 0.8742 |
| F5 | L | 112 | `H/ham_queen13_13,n-28,rinst-0` | 0.7307 | 0.9468 |
| F1 | S | 9 | `Q/small/qpe_n9` | 0.7759 | 0.8892 |
| F6 | L | 100 | `H/ham_bh_graph-2D-triag-pbc-qubitnodes_Lx-10_Ly-10_U-30_enc-stdbinary_d-4` | 0.7898 | 0.9370 |
| F1 | S | 15 | `Q/medium/qf21_n15` | 0.8390 | 0.9729 |
| F5 | S | 10 | `H/ham_complbipart-n-10_a-5_b-5` | 0.8648 | 0.8384 |
| F6 | L | 98 | `H/ham_bh_graph-2D-grid-nonpbc-qubitnodes_Lx-7_Ly-7_U-70_enc-gray_d-4` | 0.8691 | 0.9337 |

- F6's gain comes from four 2D-lattice circuits in the L band (above). The four 1D-chain Hamiltonians in the same
  band (`bh_graph-1D` Lx-10, Lx-46, Lx-60 and `fh-graph-1D` Lx-50) are unchanged (1.0000 on both metrics). The
  three 1D chains in the M band move a little on D2 (`bh_graph-1D` Lx-14 0.9972, Lx-24 0.9980, Lx-12 0.9999).
- The ten best single cases on D2 all come from the two 2D-lattice Hamiltonians, at 0.2750–0.3556.
- The ten best single cases on N2 are 0.7928–0.8616 (`ham_complbipart-n-10`, the 13×13 triangular lattice,
  `cc_n12`, the 5×15 grid).
- Sabre inserted 23,077,240 swaps against 23,133,891 on main.

## 5. Regressions (this PR vs main)

Worst circuits on D2, ranked (geometric mean over 6 cases):

| Family | Circuit | D2 | N2 |
|---|---|---|---|
| F5 | `H/ham_gnp-k_5_n-24_rinst-04` | 1.0276 | 0.9988 |
| F2 | `F/qcla_adder_10.qasm` | 1.0207 | 1.0024 |
| F2 | `F/gf2^9_mult.qasm` | 1.0175 | 1.0041 |
| F2 | `F/mod_red_21.qasm` | 1.0151 | 1.0015 |
| F2 | `Q/medium/multiply_n13` | 1.0106 | 1.0034 |
| F2 | `F/gf2^7_mult.qasm` | 1.0081 | 1.0012 |
| F5 | `H/ham_tsp_prob-pr76_Ncity-10_enc-unary` | 1.0070 | 0.9998 |
| F1 | `S/test_QFT_100_transpile` | 1.0063 | 1.0015 |

Worst circuits on N2: `gf2^9_mult` 1.0041, `qram_n20` 1.0036 (D2 1.0050), `multiply_n13` 1.0034.

Worst single cases, ranked per metric:

| Metric | Circuit | Target | Level | Ratio |
|---|---|---|---|---|
| N2 | `Q/medium/qram_n20` | heavy-hex | L2 | 1.0219 |
| N2 | `Q/medium/multiply_n13` | square | L3 | 1.0204 |
| N2 | `F/gf2^9_mult.qasm` | fake_torino | L3 | 1.0199 |
| D2 | `H/ham_gnp-k_5_n-24_rinst-04` | square | L3 | 1.1777 |
| D2 | `Q/medium/qec9xz_n17` | fake_torino | L3 | 1.1077 |
| D2 | `F/gf2^9_mult.qasm` | fake_torino | L3 | 1.0979 |
| D2 | `F/qcla_adder_10.qasm` | fake_torino | L3 | 1.0796 |
| D2 | `Q/medium/multiply_n13` | square | L3 | 1.0652 |

The next five D2 cases are 1.0476 to 1.0384: `mod_red_21` (heavy-hex L2 and fake_torino L2), `ham_tsp_prob-pr76`
(heavy-hex L3), `ham_7-uf20-0384` (fake_torino L3) and `test_QFT_100_transpile` (square L2).

- No case has N2 above 1.05. The worst N2 case is 1.0219.
- F2 (D2 1.0012) and F4 (D2 1.0018) are slightly worse as families. F2 has 10 circuits worse on D2 and 4 better.
- F1 gains in the S band (D2 0.8678) and loses a little in the M and L bands (1.0018, 1.0063). The heaviest F1
  input, `S/test_QFT_100_transpile` (6.25% of the score), is D2 1.0063 and N2 1.0015.
- Failures: none in either arm.

## 6. Stacked variant: this commit on the wait-time PR

Same benchmark, baseline = the wait-time PR (`1056668b7`), change = `9b50b12d29`.

| | Score | Change | Circuits better / same / worse |
|---|---|---|---|
| **D2** | **0.9684** | **−3.16%** | 59 / 53 / 30 |
| **N2** | **0.9898** | **−1.02%** | 64 / 53 / 25 |

Equal-band weights: D2 0.9727, N2 0.9892. Of 142 circuits, both metrics improve on 49, both regress on 15, 24 move
in opposite directions, and 54 have one metric unchanged.

| Slice | D2 | N2 |
|---|---|---|
| Level 2 / level 3 | 0.9675 / 0.9692 | 0.9897 / 0.9899 |
| square / heavy-hex / fake_torino | 0.9684 / 0.9679 / 0.9688 | 0.9908 / 0.9908 / 0.9879 |
| Width S / M / L | 0.9663 / 0.9994 / 0.9462 | 0.9790 / 0.9990 / 0.9870 |

| Family | D2 | N2 | D2 better / same / worse |
|---|---|---|---|
| F1 Fourier, phase estimation and factoring | 0.9679 | 0.9828 | 4 / 2 / 1 |
| F2 Register arithmetic | 0.9982 | 0.9994 | 11 / 13 / 7 |
| F3 Boolean, oracle, hub and parity-check circuits | 0.9965 | 0.9979 | 12 / 11 / 7 |
| F4 Variational and quantum-learning circuits | 0.9983 | 0.9985 | 4 / 1 / 1 |
| F5 Combinatorial optimization | 0.9665 | 0.9816 | 16 / 4 / 6 |
| F6 Spin/lattice simulation and quantum walks | **0.8423** | 0.9680 | 4 / 9 / 4 |
| F7 Electronic and vibrational chemistry | 0.9986 | 0.9996 | 7 / 10 / 4 |
| F8 Random and Clifford circuits | 0.9894 | 0.9912 | 1 / 3 / 0 |

- F6 in the L band: D2 0.7105. F8 gains here (L band D2 0.9831), while on main F8 is unchanged.
- Largest circuit gains on D2: `ham_graph-2D-grid-nonpbc` 5×15 0.3528, `ham_graph-2D-triag-pbc` 13×13 0.3630,
  `ham_queen13_13` 0.6624, `qpe_n9` 0.7479, `ham_complbipart-n-10` 0.8095. The ten best single cases on D2 are the
  two 2D-lattice Hamiltonians, at 0.3098–0.3713.
- Worst circuits on D2: `ham_tsp_prob-lin105_Ncity-7_enc-unary` 1.0323 (N2 1.0086), `ham_7-uf20-0384.cnf-8-res`
  1.0247, `ham_gnp-k_5_n-24_rinst-04` 1.0202, `gf2^16_mult` 1.0110, `bv_n30` 1.0109.
- Worst single cases: N2 `bv_n30` heavy-hex L2 1.0455 (no case above 1.05); D2
  `ham_tsp_prob-lin105_Ncity-7_enc-unary` square L2 1.1164.
- Sabre inserted 24,876,964 swaps against 25,117,427. Observed compute 10.7 h in both arms.

## 7. Context runs and consistency (bpc main)

| Comparison | D2 | N2 |
|---|---|---|
| this PR vs main | 0.9694 | 0.9932 |
| stacked vs the wait-time PR | 0.9684 | 0.9898 |
| stacked vs main | 0.7412 | 0.9651 |
| the wait-time PR vs main | 0.7654 | 0.9750 |

- 0.7654 × 0.9684 = 0.7412: the stacked-vs-main score is the product of the other two.
- The change gives about the same D2 on main (0.9694) and on the wait-time PR (0.9684): its effect is about the same
  with or without the wait-time heuristic.
- Per family, stacked vs main against the wait-time PR vs main (D2): F1 0.8342 / 0.8619, F2 0.8027 / 0.8041,
  F3 0.6550 / 0.6573, F4 0.7244 / 0.7256, F5 0.7538 / 0.7799, F6 0.6371 / 0.7564, F7 0.8980 / 0.8992,
  F8 0.6646 / 0.6718.
- The same change measured under bpc `19aa512e7` (EAT run 3's harness) against the wait-time PR, as ablation V5:
  D2 0.9684, N2 0.9898, the same as under bpc main. V5 was iteration 14's tree with the other three changes switched
  off, before the no-swap rule; the rule does not reach bpc's scores, because the preset pass managers skip routing
  when a circuit is already mapped.

## 8. Ablation (bpc `19aa512e7`, full profile, against the wait-time PR)

EAT's iteration-14 tree has four changes on top of the wait-time PR. Each was switched in that tree, alone or with
the trial key:

| Variant | D2 | N2 |
|---|---|---|
| V0 all off (control: identical to the wait-time PR) | 1.0000 | 1.0000 |
| V1 trial-selection key only | 0.9842 | 1.0009 |
| **V5 commuting groups only** | **0.9684** | **0.9898** |
| V12 key + swap-merge bonus | 0.9659 | 0.9906 |
| V13 key + wait-time alternative | 0.9771 | 1.0074 |
| V15 key + commuting groups | 0.9530 | 0.9904 |
| all four (EAT iteration 14) | 0.9300 | 0.9831 |

- Commuting groups gives the largest gain of the changes measured alone. (Swap-merge and the wait-time alternative
  were measured only together with the key; their solo effects below are estimated by division.)
- The effects multiply almost exactly: 0.984 (key) × 0.981 (swap-merge, V12 / V1) × 0.993 (wait-time alternative,
  V13 / V1) × 0.968 (commuting) = 0.928, against 0.930 measured for all four.

## 9. Timing

benchpress_timing, full profile, local executor. 5292 blocks (2646 of each order): 6 per case over 882 cases,
which are the 852 weighted cases plus the 30 cases of the 5 zero-weight duplicate inputs. The ratios use the 852
weighted cases. The two finished runs each ran on one host (AMD EPYC 7763). Each block runs both arms on that host,
as B E E B or E B B E. Timed: CPU time of pass-manager construction plus `PassManager.run`. Weighted geometric mean
with the comparison's weights. The local executor was used because the cluster's batch system was too slow for the
LSF executor that day.

### This PR vs main

| Result | Ratio | 95% CI |
|---|---|---|
| **Runtime ratio (CPU, weighted)** | 1.017 (+1.7%) | 1.015–1.018 |

Slices (CPU ratio, 95% CI): level 2 1.018 (1.016–1.020), level 3 1.015 (1.012–1.017); square 1.015, heavy-hex 1.019,
fake_torino 1.016; width S 1.018, M 1.015, L 1.017; families F1 1.017, F2 1.022, F3 1.023, F4 1.007, F5 1.021,
F6 1.016, F7 1.008 (0.999–1.017), F8 1.017. Unweighted geometric mean 1.020; total-time ratio (sum of per-compile means)
1.000; pass-manager construction 1.008, `PassManager.run` 1.017. Balance: 2646 / 2646 valid blocks in each order, order
effect 0.999 (0.998–1.001). Report: `bpc-results/main-commuting-timing/reports/timing.md`.

### Stacked vs the wait-time PR

| Result | Ratio | 95% CI |
|---|---|---|
| **Runtime ratio (CPU, weighted)** | **1.013** (+1.3%) | 1.012 – 1.015 |
| Runtime ratio (wall, weighted) | 1.013 | 1.012 – 1.015 |
| Unweighted geometric mean over cases (CPU) | 1.018 | |
| Total-time ratio (CPU, sum of per-compile means) | 1.007 | |
| Pass-manager construction only (CPU) | 1.003 | |
| `PassManager.run` only (CPU) | 1.014 | |

| Slice | Ratio (CPU) | 95% CI |
|---|---|---|
| Level 2 / level 3 | 1.017 / 1.010 | 1.015 – 1.018 / 1.007 – 1.012 |
| square / heavy-hex / fake_torino | 1.015 / 1.015 / 1.009 | |
| Width S / M / L | 1.020 / 1.015 / 1.009 | |
| F1 / F2 / F3 / F4 | 1.013 / 1.023 / 1.013 / 1.009 | |
| F5 / F6 / F7 / F8 | 1.004 / 1.025 / 1.015 / 1.005 | |

- Order effect (B E E B ÷ E B B E within a case): 0.999 (95% CI 0.997 – 1.000).
- The slowest circuit is `ham_graph-2D-triag-pbc` 13×13, 1.080 (1.069 – 1.091). In this comparison it has the
  second-largest depth gain (D2 0.3630). Next: `knn_n31` 1.063, `swap_test_n115` 1.053, `swap_test_n25` 1.049, and
  `ham_graph-2D-grid-nonpbc` 5×15 1.047, which has the largest depth gain (D2 0.3528).
- The fastest is `ham_queen13_13` at 0.657 (0.534 – 0.810), although it has the third-largest depth gain (D2
  0.6624). `qpe_n9` (D2 0.7479) is 1.012. Compile time does not follow the depth gain.
- 31 blocks had baseline drift above 10%; median absolute baseline drift +0.3%; 28 contended compiles (wall/CPU
  above 1.15). In 44 blocks (`bv_n30`, `bv_n70`) two compiles of one arm with the same seed gave different circuits
  with the same N2 and D2.

### Stacked vs main (wait-time PR + this change)

| Result | Ratio | 95% CI |
|---|---|---|
| **Runtime ratio (CPU, weighted)** | **1.082** (+8.2%) | 1.071 – 1.092 |
| `PassManager.run` only (CPU) | 1.082 | |
| Pass-manager construction only (CPU) | 1.003 | |

- By width: S 1.015, M 1.013, L 1.164. By family: F1 1.019, F2 1.187, F3 1.167, F4 1.049, F5 1.051, F6 1.080,
  F7 0.955, F8 1.167.
- Most of this is the wait-time PR: about 1.068 by division (1.082 / 1.013).
- Order effect: 1.000 (95% CI 0.998 – 1.002).

## 10. Tests

- **On-main branch** (`30bae05765`): `cargo fmt --all -- --check` with Rust 1.89 (from `rust-toolchain.toml`) is
  clean; the release build (fat LTO) succeeds;
  `python -m unittest test.python.transpiler.test_sabre_swap test.python.transpiler.test_sabre_layout` ran 164
  tests, OK (skipped=1).
- **Stacked branch** (`9b50b12d29`): the same suites run 210 tests with 7 failures. All 7 are failures the wait-time
  PR has on its own, from its changed layout expectations: `test_default_heuristic_is_wait_time` ×4,
  `test_integration_with_pass_manager`, `test_layout_many_search_trials`, `test_starting_layout`. The wait-time PR
  alone has 8 (also `test_layout_with_classical_bits`). No new failures.
- **New tests** (in the commit):
  - `test_trivial_commuting_unchanged_for_any_seed`: 64 seeds, `trials=8`, on a 5-qubit ring: the circuit of
    `test_trivial_with_target` followed by three layers of commuting `cz` gates (each layer a `cz` ring plus
    `rx(0.1)` on every qubit). The output must equal the input.
  - `test_trivial_commuting_in_control_flow_same_for_any_seed`: the same `cz` layers inside an `if_test` block. The
    output must be the same for all 64 seeds.
  - On EAT iteration 14's build (before the no-swap rule) they fail: 16 of 64 seeds in the first, and the
    control-flow case. On the wait-time PR build they pass.

## 11. Already-mapped probe

Qiskit's `test_trivial_with_target` routes an already-mapped 5-qubit ring circuit with `SabreSwap(target, "basic")`
and `seed=None`, and asserts that the output equals the input. Without the no-swap rule, a commuting trial can
reorder commuting gates (for example `cx(1,0)` before `cx(1,2)`), and when that trial is selected the output
differs from the input. On main and on the wait-time PR, the selection is fewest swaps, then lowest trial index.
Every trial needs 0 swaps on this circuit, so the first trial wins, and the output changes when the first trial is
a commuting trial. EAT's trees also change the trial selection (the trial key). DEVIATIONS.md D13 reports that in
iteration 16's tree that key picked the reordered trial because it lowers two-qubit depth from 4 to 3. With
`wait_time`, iteration 14's counts below grow with the trial count. Because the test draws a fresh seed each run, it
fails only sometimes.

Probe: 400 seeds of the test's circuit (and of two more already-mapped circuits), heuristics `basic`, `lookahead`,
`decay`, `wait_time`, at 1, 4, 8 and 32 trials (`probe_trivial.py`):

| Build | test circuit, `basic` | test circuit, `wait_time`, trials 1 / 4 / 8 / 32 |
|---|---|---|
| wait-time PR `1056668b7` | 0/400 changed | 0 / 0 / 0 / 0 of 400 |
| EAT iteration 14 (before the rule) | 10/400 | 10 / 39 / 88 / 264 of 400 |
| with the rule (the two builds below) | 0/400 | 0/400 for every heuristic and trial count |

The probe ran on two builds with the rule: the stacked branch (`pr1_launch.sh`) and iteration 14's series plus
the rule (`mapped_fix_job.sh`). It was not run on the on-main build: it loops over the `wait_time` heuristic, which
main does not have. On the on-main build, the rule is covered by the two new tests and by
`test_trivial_with_target`, which pass (section 10).

This does not affect the benchmark scores: the preset pass managers skip routing when a circuit is already mapped.

## 12. Reproduce

- **Benchmark and timing:** `validate.sh`. `bash validate.sh bpc [NAME ...]` runs the benchpress-compare full runs
  with the commands used here (names: `main-vs-maincommuting-local`, `pr1-vs-ophir`, `pr1-vs-main`,
  `ophir-vs-main`), and `bash validate.sh timing [NAME ...]` runs benchpress_timing on a finished run. Unless
  `EXECUTOR` is set, each bpc run uses the executor its reported run used (local for the on-main run, LSF for the
  other three). Each run writes `<results root>/reports/report.md` (bpc) or `<timing root>/reports/timing.md`
  (timing). The paths are placeholders set by environment variables; see the script header.
- **Tests:** `SRC=<checkout> PY=<python with the build installed> bash validate.sh tests` runs the `cargo fmt` check
  and the two Sabre suites from a copy of `test/`, as above.
- **Unitary equivalence:** `run_validation.py` (writes `unitary-validation-report.md`).
- **Already-mapped probe:** `PY -I probe_trivial.py LABEL` with a build's Python (workspace:
  `pr-work/ccc-stage/probe_trivial.py`). It loops over the `wait_time` heuristic, so as written it needs a build that
  has it (the stacked branch); on a main-based build, drop `wait_time` from its heuristic list.
- **Ablation:** variant trees built from iteration 14's tree by `pr-work/ccc-stage/ablation_launch.sh` (workspace),
  measured with bpc `19aa512e7`.

Report data in the workspace (each dir has `report.md`, `result.json`, `summary.json`, `cases.csv`, `charts/`):

| Comparison | Directory (under `pr-work/bpc-results/`) |
|---|---|
| this PR vs main | `main-commuting/reports/` (run `main-vs-maincommuting-local`) |
| stacked vs the wait-time PR | `pr1-bpcmain/pr1-vs-ophir/reports/` |
| stacked vs main | `pr1-bpcmain/pr1-vs-main/reports/` |
| the wait-time PR vs main | `pr1-bpcmain/ophir-vs-main/reports/` |
| timing, stacked vs the wait-time PR / vs main | `pr1-timing/{pr1-vs-ophir,pr1-vs-main}-timing-local/reports/timing.md` |
| slim alternatives vs main | `slim/main-vs-slim-{a,b}/reports/` |

## 13. Caveats

- **Correctness scope of the benchmark.** benchpress-compare verifies that every accepted output is legal on its
  target. It does not compare the output with the input circuit. Equivalence is checked by `run_validation.py` on
  small circuits (PASS: SabreSwap 21,280/21,280 routings equivalent, 1,914 of them with reordered gates; transpile O2/O3 1,216/1,216 equivalent (5 only up to a global phase; main's own build: 46); 2,048/2,048 already-mapped circuits returned unchanged). The global-phase-only outputs are not from this change: on main's own build, transpile at O2/O3 returns diag_phase_net8 on the 8-qubit line with its unitary times -1 (global phase off by pi, introduced by Optimize1qGatesDecomposition after TwoQubitPeepholeOptimization). It is an upstream issue, not yet reported).
- **1 in 32 trials.** Which routing trials are commuting trials depends on the seed. Whether a circuit gains in a
  given compile depends on whether a commuting trial runs and wins the normal selection (fewest swaps, then trial
  index). A commuting trial takes the place of the plain trial its seed would have run, so a circuit can also get
  worse when that plain trial would have won. 3 seeds per case; the report treats seed spread as descriptive and
  makes no significance claim.
- **Concentration.** Most of the D2 gain is in F6, and within it in four wide 2D-lattice circuits. The headline
  depends on the frozen weights: with equal band weights, D2 is 0.9747 instead of 0.9694 (0.9727 instead of 0.9684
  for the stacked variant).
- **Separate runs.** The on-main run used the local executor (30 workers on one host), the three stacked-variant runs
  the LSF executor, on different days. Comparisons across them (for example 0.9694 on main against 0.9684 on the
  wait-time PR) are between separate runs with different baselines.
- **Timing.** One host, local executor. The on-main timing (1.017) is from the same setup. The
  "observed compute" in the bpc reports (10.6 h / 10.7 h per arm) is a resource diagnostic, not a timing result.
- **Ablation tree.** The ablation measured iteration 14's code with features switched off, not the ported commit.
  The ported commit gives the same D2 and N2 as V5 (section 7).
- **Release note.** The commit has no release note yet.

## Alternatives considered (not chosen)

Two smaller rewrites reuse Qiskit's `CommutationChecker`, measured with bpc main, full profile, against main:

| Version | Code lines | D2 | N2 |
|---|---|---|---|
| this PR | 664 | 0.9694 | 0.9932 |
| slim B | 563 | 0.9706 | 0.9937 |
| slim A | 512 | 0.9740 | 0.9951 |

Slim A loses the F1/QFT gain (F1 D2 0.9990, against 0.9756 for this PR).
