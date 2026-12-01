# Sabre: route groups of commuting gates in any order, in 1 of 32 routing trials

## Summary

Sabre routes the gates on each qubit in the order they are written. When consecutive gates on a qubit commute, that
order is not needed, but Sabre keeps it and often spends swaps, and two-qubit depth, to do so.

This PR lets 1 in 32 routing trials route a commutation-aware form of the circuit, in which a group of commuting gates
on a wire may be routed in any order. The other trials and the layout search are unchanged, and the existing trial
selection picks the result.

- One commit on main (`1298f960b7`). Rust changes in `crates/transpiler/src/passes/sabre/` (`dag.rs`, `route.rs`),
  plus two new tests in `test/python/transpiler/test_sabre_swap.py`.
- On by default. No new argument or option.
- Only gates that commute are reordered. No gate is rewritten.
- benchpress-compare, full profile (852 cases), against main: two-qubit depth D2 0.9694 (−3.06%), two-qubit gate
  count N2 0.9932 (−0.68%). Most of the gain is in spin/lattice simulation (F6, D2 0.8210).
- Compile time against main: 1.017 (+1.7%) (95% CI 1.015–1.018).

## How it works

### The commuting form of the routing DAG (`dag.rs`)

`SabreDAG` gets a new field, `commuting: Option<Box<SabreDAG>>`. `SabreDAG::from_dag` fills it with a second DAG of
the same circuit, built by `commuting_from_dag`. It is `None` when no two-qubit gate could move past another one.

- On each wire, consecutive gates form a group as long as they all commute, on that wire, with one common
  single-qubit Pauli. The members of a group depend on what came before the group on that wire, not on each other,
  so they may be routed in any order. The first gate that does not fit closes the group and depends on all of its
  members (through one `Synchronize` node when there are several).
- The test uses the gate matrices. `pauli_mask` gives the set of Z, X and Y that a two-qubit gate commutes with on
  each of its qubits; `pauli_mask_1q` does the same for a single-qubit gate. Two gates may swap places when, on every
  wire they share, these sets intersect. Commutator entries below `COMMUTE_TOL = 1e-12` count as zero. Operations without
  a static one- or two-qubit matrix (control flow, measurements, barriers and other directives, anything on a
  classical wire) commute with nothing.
- A single-qubit gate that commutes with the open group on its wire is attached to the group's last member and is
  routed with it; otherwise it closes the group. A two-qubit gate whose last node on both wires is the same
  two-qubit node (a run on the same pair) is merged into that node when it may move up to it on both wires, as in the
  plain DAG; the node's accumulated matrix is updated so later tests see the product.
- A group holds at most `MAX_GROUP_MEMBERS = 6` members per wire. A member is a node of the routing DAG, and a node
  can carry a merged run of gates on one pair plus attached single-qubit gates. So a gate overtakes at most 5 earlier
  nodes on each of its wires.

### Which trials use it (`route.rs`, `swap_map_trial`)

A routing trial routes the commuting form when its seed has bits 57–61 all set, `(seed >> 57) & 31 == 31`. Trial
seeds are pseudo-random, so this is 1 in 32 trials on average. The layout search is unchanged: its forward and
backward passes use `only_interactions()`, which drops the commuting form. The usual selection (fewest swaps, then
trial index) decides whether a commuting trial wins. The number of trials is unchanged: a commuting trial takes
the place of the plain trial its seed would have routed. Trials that do not use the commuting form route exactly
as before.

### Several ready gates on one qubit (`route.rs`)

Sabre's front layer holds at most one gate per qubit. In the commuting form, several ready gates can share a qubit.

- `place_in_front`: when a ready gate collides with a front-layer gate on one qubit, the gate whose two qubits are
  closer on the device takes the front place. The other goes into a per-qubit deferred list under both of its qubits
  (`defer`), and into the first lookahead layer if it fits there. A gate that collides on both qubits is deferred.
- A deferred gate is routed as soon as a swap makes it adjacent (`routable_deferred_on_qubit`). When a front-layer
  gate is routed, the deferred gates on its qubits that are now adjacent are routed, and the closest remaining one
  that fits moves into the front layer.
- If the front layer empties while deferred gates remain, they re-enter the front layer.
- A deferred gate joins the first lookahead layer if that layer has room on both its qubits. When a trial starts,
  the gates deferred at that point also count as front-layer gates when the lookahead layers are filled, so their
  successors can enter the lookahead. Gates deferred later in the trial do not get this, and neither do their
  successors.

### Already-mapped circuits are unchanged (`routable_without_swaps`)

Before a trial switches to the commuting form, it checks whether every two-qubit interaction, including those inside
control-flow blocks, is already on a coupling edge under the trial's initial layout. If so, the trial routes the
plain form, and an already-mapped circuit comes back unchanged, as `test_trivial_with_target` requires.

`control_flow_inner_layout` is moved out of `try_route` so that this check can reuse it; its logic is unchanged.
`reverse_dag` also reverses the commuting form.

## Results

benchpress-compare (main, `e56bafe`), profile `full`: 142 weighted circuits × 3 targets (square, heavy-hex,
fake_torino) × optimization levels 2 and 3 = 852 cases, 3 seeds, master seed 20261109. A score is the weighted
geometric mean of the per-case ratios (this change / baseline); below 1 is better. All 5292 observations succeeded
in every run.

### This PR vs main `1298f96`

| | D2 | N2 |
|---|---|---|
| **All** | **0.9694** (−3.06%) | **0.9932** (−0.68%) |
| Circuits better / same / worse | 44 / 66 / 32 | 40 / 68 / 34 |
| Level 2 / level 3 | 0.9706 / 0.9683 | 0.9931 / 0.9933 |
| square / heavy-hex / fake_torino | 0.9709 / 0.9680 / 0.9694 | 0.9942 / 0.9925 / 0.9930 |
| Width S (8–24) / M (25–64) / L (65–133 qubits) | 0.9729 / 0.9987 / 0.9465 | 0.9844 / 0.9993 / 0.9919 |

| Family | D2 | N2 |
|---|---|---|
| F1 Fourier, phase estimation and factoring | 0.9756 | 0.9894 |
| F2 Register arithmetic | 1.0012 | 1.0001 |
| F3 Boolean, oracle, hub and parity-check circuits | 0.9950 | 0.9970 |
| F4 Variational and quantum-learning circuits | 1.0018 | 1.0005 |
| F5 Combinatorial optimization | 0.9766 | 0.9875 |
| F6 Spin/lattice simulation and quantum walks | **0.8210** | 0.9717 |
| F7 Electronic and vibrational chemistry | 0.9992 | 0.9999 |
| F8 Random and Clifford circuits | 1.0000 | 1.0000 |

- The gain is concentrated where gates commute. In F6 it comes from the wide 2D-lattice Hamiltonians (F6 in the L
  band: D2 0.6742). The four 1D-chain Hamiltonians in the L band are unchanged (1.0000); those in the M band move
  by 0.3% or less. The two largest circuit gains are `ham_graph-2D-triag-pbc` 13×13 (D2 0.3248) and
  `ham_graph-2D-grid-nonpbc` 5×15 (D2 0.3361).
- F2 and F4 are slightly worse on depth (+0.12% and +0.18%).
- The worst single case on N2 is `qram_n20` on heavy-hex L2, at 1.0219; no case is above 1.05. The worst single
  case on D2 is `ham_gnp-k_5_n-24_rinst-04` on square L3, at 1.1777.
- Sabre inserted 23.08M swaps, against 23.13M on main.
- Observed compute was 10.6 h in both arms. This is a resource diagnostic, not the timing benchmark below.
- benchpress-compare verifies that every output is legal on its target. It does not compare the output with the
  input circuit. `run_validation.py` checks equivalence on small circuits; result:
  PASS: SabreSwap 21,280/21,280 routings equivalent, 1,914 of them with reordered gates; transpile O2/O3 1,216/1,216 equivalent (5 only up to a global phase; main's own build: 46); 2,048/2,048 already-mapped circuits returned unchanged.

### Stacked variant: the same commit on the wait-time PR

Branch `sabre-commuting-groups` (`9b50b12d29`) is this commit on top of the wait-time Sabre PR (branch
`sabre-wait-time-aware-swap-scoring`, `1056668b7`, which is main `1298f96` + 7 commits). Same benchmark:

| Comparison | D2 | N2 |
|---|---|---|
| stacked vs the wait-time PR | 0.9684 (−3.16%) | 0.9898 (−1.02%) |
| stacked vs main | 0.7412 | 0.9651 |
| (context) the wait-time PR vs main | 0.7654 | 0.9750 |
| commuting groups alone vs the wait-time PR, under bpc `19aa512e7` (EAT's harness; ablation V5, below) | 0.9684 | 0.9898 |

- Against the wait-time PR, D2 is better on 59 circuits, the same on 53 and worse on 30. N2 is better on 64, the
  same on 53 and worse on 25.
- Families (D2): F6 0.8423, F5 0.9665, F1 0.9679, F8 0.9894; F2, F3, F4 and F7 are 0.9965–0.9986. Wide circuits
  (L band): 0.9462.
- No case has N2 above 1.05; the worst is `bv_n30` on heavy-hex L2, at 1.0455.
- The largest gains are again 2D-lattice Hamiltonians, with case D2 0.31–0.37.
- Sabre inserted 24.88M swaps, against 25.12M.
- The gain is about the same on main (D2 0.9694) and on the wait-time PR (D2 0.9684), and the two changes multiply:
  0.7654 × 0.9684 = 0.7412.

## Ablation

EAT's iteration-14 tree has four changes on top of the wait-time PR. In that tree each change was switched on alone,
or with the trial key, and measured against the wait-time PR (bpc `19aa512e7`, full profile):

| Variant | D2 | N2 |
|---|---|---|
| V0 all off (control: identical to the wait-time PR) | 1.0000 | 1.0000 |
| V1 trial-selection key only | 0.9842 | 1.0009 |
| **V5 commuting groups only (this change)** | **0.9684** | **0.9898** |
| V12 key + swap-merge bonus | 0.9659 | 0.9906 |
| V13 key + wait-time alternative | 0.9771 | 1.0074 |
| V15 key + commuting groups | 0.9530 | 0.9904 |
| all four (EAT iteration 14) | 0.9300 | 0.9831 |

Commuting groups gives the largest gain of the changes measured alone. Swap-merge and the wait-time alternative
were measured only together with the trial key, so their solo effects below are estimates (V12 / V1 and V13 / V1),
not measurements. The effects multiply almost exactly: 0.984 (key) × 0.981 (swap-merge, V12 / V1) × 0.993
(wait-time alternative, V13 / V1) × 0.968 (commuting) = 0.928, against 0.930 measured for all four.

## Timing

benchpress_timing (from benchpress-compare main), full profile. 5292 blocks: 6 per case over 882 cases, which are the
852 weighted cases plus the cases of the 5 zero-weight duplicate inputs. The ratios use the 852 weighted cases. Each
block runs both arms on one host, as B E E B or E B B E. Timed: CPU time of pass-manager construction plus
`PassManager.run`. Weighted geometric mean.

| Comparison | runtime ratio | 95% CI |
|---|---|---|
| **this PR vs main** | 1.017 (+1.7%) | 1.015–1.018 |
| stacked vs the wait-time PR | 1.013 (+1.3%) | 1.012 – 1.015 |
| stacked vs main (wait-time PR + this change) | 1.082 (+8.2%) | 1.071 – 1.092 |

- On top of the wait-time PR this change costs +1.3%. It is largest on spin/lattice circuits (F6, +2.5%) and
  register arithmetic (F2, +2.3%); the other families are +0.4% to +1.5%, and wide circuits (L band) +0.9%.
- Most of the stacked +8.2% against main is the wait-time PR: about 1.068 by division (1.082 / 1.013).
- The timing runs used benchpress_timing's local executor on one 32-slot host, because the cluster's batch system
  was too slow for the LSF executor that day. Order effect (B E E B ÷ E B B E): 0.999 and 1.000.

## Tests

- This branch: `cargo fmt --all -- --check` with Rust 1.89 (`rust-toolchain.toml`) is clean, and the release build
  succeeds. `python -m unittest test.python.transpiler.test_sabre_swap test.python.transpiler.test_sabre_layout`:
  ran 164 tests, OK (skipped=1).
- Two new tests in `test_sabre_swap.py`:
  - `test_trivial_commuting_unchanged_for_any_seed`: an already-mapped circuit on a 5-qubit ring (the circuit of
    `test_trivial_with_target`, then three layers of commuting `cz` gates) comes back unchanged for 64 seeds, with
    8 trials each.
  - `test_trivial_commuting_in_control_flow_same_for_any_seed`: the same `cz` layers inside an `if_test` block are
    routed the same way for all 64 seeds.
  - On a build without the no-swap rule (EAT iteration 14) both fail: 16 of 64 seeds in the first, and the
    control-flow case. On the wait-time PR build they pass.
- An already-mapped probe (400 seeds, the circuit of `test_trivial_with_target`): without the rule, iteration 14
  changed the circuit on 10/400 seeds with `basic`, and with `wait_time` on 10 / 39 / 88 / 264 of 400 at 1 / 4 / 8 /
  32 trials. With the rule, on the stacked branch's build: 0/400 for every heuristic and trial count. The probe
  loops over `wait_time`, which main does not have, so it was not run on this branch's build. On this branch the
  two new tests and `test_trivial_with_target` pass.
- Stacked branch: the same two suites run 210 tests with 7 failures. All 7 are failures the wait-time PR has on its
  own, from its changed layout expectations (`test_default_heuristic_is_wait_time` ×4,
  `test_integration_with_pass_manager`, `test_layout_many_search_trials`, `test_starting_layout`). The wait-time PR
  alone has 8 (also `test_layout_with_classical_bits`). No new failures.

## Constants

- `MAX_GROUP_MEMBERS = 6`: chosen among 2, 3 and 6. With 2 or 3 the commuting trials kept almost none of their depth
  gain. Without a cap, run-ahead was unbounded and broke a Clifford-copy correctness check.
- 1 in 32 trials (`(seed >> 57) & 31 == 31`): set by compile time. A quarter or a sixteenth of the trials made whole
  compiles of all-commuting Hamiltonian circuits more than 20% slower. That is the EAT agents' own timing on their
  44-circuit evolve panel, on the wait-time tree, not a benchpress_timing run.
- `COMMUTE_TOL = 1e-12`: absorbs floating-point rounding of synthesized unitaries only. Not tuned.

## Size

| File | code lines added / removed |
|---|---|
| `crates/transpiler/src/passes/sabre/dag.rs` | +350 / −6 |
| `crates/transpiler/src/passes/sabre/route.rs` | +276 / −40 |
| `test/python/transpiler/test_sabre_swap.py` | +38 |
| **Total** | **+664 / −46** |

Counted as non-blank, non-comment lines; there are also 79 added comment lines (`git diff --numstat`: 3 files,
+771 / −53). This is a lot of code for a routing change.

Alternatives considered: two smaller rewrites that reuse Qiskit's `CommutationChecker` were measured on the same
benchmark against main and not chosen. One has 563 code lines (D2 0.9706, N2 0.9937); the other has 512 (D2 0.9740,
N2 0.9951) and loses the F1/QFT gain. This version keeps the full gain.

## Limits

- **Size.** +664 code lines, split between building the commuting DAG with its matrix test (`dag.rs`) and
  handling deferred gates during routing (`route.rs`).
- **Only 1 in 32 routing trials,** chosen by seed bits. Which trials are commuting trials depends on the seed. A
  compile with few routing trials may run none, and then its result is the same as without this change. A circuit
  gains only when a commuting trial wins the normal selection. It can also get worse: the plain trial that a
  commuting trial replaced might have won, and a commuting trial that wins on swaps can still be deeper.
- **The gain is concentrated.** Most of the D2 gain is in F6, and within F6 in a few wide 2D lattices. F1 and F5 gain
  about 2.4% on depth. F2, F3, F4, F7 and F8 move by 0.5% or less, and F2 and F4 are slightly worse.
- **Local reordering only.** A group is consecutive gates on one wire, at most 6 nodes. A gate never moves past a
  gate it does not commute with.
- **Commutation from matrices.** Operations without a static one- or two-qubit matrix are treated as commuting with
  nothing. The commuting form is built for every routed circuit, even when no trial uses it.
- **Output for a fixed seed can change** against main, for any circuit with commuting gates where a commuting trial
  runs and wins.
- **Validation scope.** benchpress-compare checks target legality, not equivalence. The equivalence check
  (`run_validation.py`) covers small circuits only (at most 8 qubits); result:
  PASS: SabreSwap 21,280/21,280 routings equivalent, 1,914 of them with reordered gates; transpile O2/O3 1,216/1,216 equivalent (5 only up to a global phase; main's own build: 46); 2,048/2,048 already-mapped circuits returned unchanged. Timing was measured on one host.
- **No release note yet.** One is still to be added.

## Origin

Found by EAT, an automated agent search over the Sabre code (run 3, iterations 13–14; EAT task commits `3dc9d24dc`
and `1acfeca8d`). Iteration 13's version had no group cap and failed a Clifford-copy correctness check; iteration 14
added the cap. In an ablation of iteration 14's four changes, commuting groups gave the largest gain of the changes measured
alone, so it is ported here alone, without the run's other changes (trial-selection key, swap-merge bonus, wait-time
alternative, swap-buffer reuse). The no-swap rule was added by hand after we found that commuting trials reorder
already-mapped circuits; the agents found the same rule on their own in iteration 17.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
