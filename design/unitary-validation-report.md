# Sabre commuting groups — unitary-equivalence validation

**PASS** — SabreSwap: 21,280/21,280 routings correct (19,167 distinct outputs checked, 1,914 routings with a reordered output). transpile L2/L3: 1,216/1,216 correct (5 of them equal only up to a global phase). Already-mapped: 2,048/2,048 returned unchanged. Self-checks: 11/11 pass.

Build: Qiskit 2.6.0.dev0 (sabre-commuting-groups-on-main 30bae05765 (dev_build)); numpy 2.5.5; Python 3.12.12. Heuristic: build default. SabreSwap seeds 0..255 plus 24 commuting-class seeds; transpile seeds 0..7. Run: 2026-12-01T10:52:31+00:00, 8.2 min.

How it checks. Each circuit (at most 8 qubits) is routed on each coupling map it fits. Every distinct routed output is checked once: it keeps its width, carries layout metadata, has every two-qubit gate on a coupling edge, and is the same operator as the input — layout-aware, global phase kept, at Operator's default tolerances (rtol 1e-5, atol 1e-8).

- SabreSwap outputs: the SWAPs are undone by relabelling (a SWAP is exactly a relabelling). That leaves the routed gates on the input's qubits; their matrix must equal the input's, and the relabelling at the end must equal the reported final layout. On maps of at most 8 qubits, Operator.from_circuit on the full routed circuit is a second check on some outputs.
- transpile outputs: simulated on the physical qubits they touch, with every input basis state on the virtual qubits and ancillas in |0> (4 random input states where that is more than 2^16 amplitudes, on the 19-qubit heavy-hex map). The final virtual positions must hold the input's matrix times those states and every ancilla must be back in |0>.
- Measurements and if_test: one matrix per measurement outcome (each clbit is written once), compared the same way. SabreSwap outputs must match exactly; transpile outputs may differ by one phase per outcome (levels 2 and 3 remove diagonal gates before measurements, which changes only that phase).
- Reordered: on some qubit, the sequence of gates (SWAPs removed, control-flow blocks not inspected) differs from the input's. Only a commuting trial can do that, so it shows that commuting trials ran and won.

## SabreSwap, one trial per seed, trivial initial layout

| Circuit | Qubits | Map | Routings | Distinct outputs | Reordered | Reordered on commuting-trial seeds | Correct |
|---|---|---|---|---|---|---|---|
| qaoa_complete6 | 6 | line8 | 280 | 279 | 29 | 29/29 | 280/280 |
| qaoa_complete6 | 6 | ring8 | 280 | 280 | 29 | 29/29 | 280/280 |
| qaoa_complete6 | 6 | grid2x3 | 280 | 280 | 29 | 29/29 | 280/280 |
| qaoa_complete6 | 6 | grid2x4 | 280 | 280 | 29 | 29/29 | 280/280 |
| qaoa_complete6 | 6 | heavyhex19 | 280 | 280 | 29 | 29/29 | 280/280 |
| qaoa_cube8 | 8 | line8 | 280 | 147 | 29 | 29/29 | 280/280 |
| qaoa_cube8 | 8 | ring8 | 280 | 174 | 29 | 29/29 | 280/280 |
| qaoa_cube8 | 8 | grid2x4 | 280 | 48 | 29 | 29/29 | 280/280 |
| qaoa_cube8 | 8 | heavyhex19 | 280 | 280 | 29 | 29/29 | 280/280 |
| ising_lattice2x4 | 8 | line8 | 280 | 280 | 29 | 29/29 | 280/280 |
| ising_lattice2x4 | 8 | ring8 | 280 | 248 | 29 | 29/29 | 280/280 |
| ising_lattice2x4 | 8 | grid2x4 | 280 | 263 | 29 | 29/29 | 280/280 |
| ising_lattice2x4 | 8 | heavyhex19 | 280 | 280 | 29 | 29/29 | 280/280 |
| cx_fan_control7 | 7 | line8 | 280 | 280 | 29 | 29/29 | 280/280 |
| cx_fan_control7 | 7 | ring8 | 280 | 280 | 29 | 29/29 | 280/280 |
| cx_fan_control7 | 7 | grid2x4 | 280 | 280 | 29 | 29/29 | 280/280 |
| cx_fan_control7 | 7 | heavyhex19 | 280 | 280 | 29 | 29/29 | 280/280 |
| cx_fan_target7 | 7 | line8 | 280 | 280 | 29 | 29/29 | 280/280 |
| cx_fan_target7 | 7 | ring8 | 280 | 280 | 29 | 29/29 | 280/280 |
| cx_fan_target7 | 7 | grid2x4 | 280 | 280 | 29 | 29/29 | 280/280 |
| cx_fan_target7 | 7 | heavyhex19 | 280 | 280 | 29 | 29/29 | 280/280 |
| cx_fans_mixed6 | 6 | line8 | 280 | 280 | 29 | 29/29 | 280/280 |
| cx_fans_mixed6 | 6 | ring8 | 280 | 280 | 29 | 29/29 | 280/280 |
| cx_fans_mixed6 | 6 | grid2x3 | 280 | 280 | 29 | 29/29 | 280/280 |
| cx_fans_mixed6 | 6 | grid2x4 | 280 | 279 | 29 | 29/29 | 280/280 |
| cx_fans_mixed6 | 6 | heavyhex19 | 280 | 280 | 29 | 29/29 | 280/280 |
| qft_cp8 | 8 | line8 | 280 | 280 | 29 | 29/29 | 280/280 |
| qft_cp8 | 8 | ring8 | 280 | 280 | 29 | 29/29 | 280/280 |
| qft_cp8 | 8 | grid2x4 | 280 | 280 | 29 | 29/29 | 280/280 |
| qft_cp8 | 8 | heavyhex19 | 280 | 280 | 29 | 29/29 | 280/280 |
| qft_cu1_6 | 6 | line8 | 280 | 236 | 29 | 29/29 | 280/280 |
| qft_cu1_6 | 6 | ring8 | 280 | 259 | 29 | 29/29 | 280/280 |
| qft_cu1_6 | 6 | grid2x3 | 280 | 253 | 29 | 29/29 | 280/280 |
| qft_cu1_6 | 6 | grid2x4 | 280 | 257 | 29 | 29/29 | 280/280 |
| qft_cu1_6 | 6 | heavyhex19 | 280 | 280 | 29 | 29/29 | 280/280 |
| diag_phase_net8 | 8 | line8 | 280 | 280 | 29 | 29/29 | 280/280 |
| diag_phase_net8 | 8 | ring8 | 280 | 280 | 29 | 29/29 | 280/280 |
| diag_phase_net8 | 8 | grid2x4 | 280 | 280 | 29 | 29/29 | 280/280 |
| diag_phase_net8 | 8 | heavyhex19 | 280 | 280 | 29 | 29/29 | 280/280 |
| trotter_heisenberg6 | 6 | line8 | 280 | 144 | 0 | 0/29 | 280/280 |
| trotter_heisenberg6 | 6 | ring8 | 280 | 43 | 0 | 0/29 | 280/280 |
| trotter_heisenberg6 | 6 | grid2x3 | 280 | 236 | 0 | 0/29 | 280/280 |
| trotter_heisenberg6 | 6 | grid2x4 | 280 | 189 | 0 | 0/29 | 280/280 |
| trotter_heisenberg6 | 6 | heavyhex19 | 280 | 280 | 0 | 0/29 | 280/280 |
| trotter_tfim_cube8 | 8 | line8 | 280 | 147 | 29 | 29/29 | 280/280 |
| trotter_tfim_cube8 | 8 | ring8 | 280 | 174 | 29 | 29/29 | 280/280 |
| trotter_tfim_cube8 | 8 | grid2x4 | 280 | 48 | 29 | 29/29 | 280/280 |
| trotter_tfim_cube8 | 8 | heavyhex19 | 280 | 280 | 29 | 29/29 | 280/280 |
| random8 | 8 | line8 | 280 | 280 | 29 | 29/29 | 280/280 |
| random8 | 8 | ring8 | 280 | 280 | 29 | 29/29 | 280/280 |
| random8 | 8 | grid2x4 | 280 | 280 | 29 | 29/29 | 280/280 |
| random8 | 8 | heavyhex19 | 280 | 280 | 29 | 29/29 | 280/280 |
| random_commuting8 | 8 | line8 | 280 | 280 | 29 | 29/29 | 280/280 |
| random_commuting8 | 8 | ring8 | 280 | 280 | 29 | 29/29 | 280/280 |
| random_commuting8 | 8 | grid2x4 | 280 | 280 | 29 | 29/29 | 280/280 |
| random_commuting8 | 8 | heavyhex19 | 280 | 280 | 29 | 29/29 | 280/280 |
| su4_blocks6 | 6 | line8 | 280 | 127 | 0 | 0/29 | 280/280 |
| su4_blocks6 | 6 | ring8 | 280 | 246 | 0 | 0/29 | 280/280 |
| su4_blocks6 | 6 | grid2x3 | 280 | 146 | 0 | 0/29 | 280/280 |
| su4_blocks6 | 6 | grid2x4 | 280 | 238 | 0 | 0/29 | 280/280 |
| su4_blocks6 | 6 | heavyhex19 | 280 | 280 | 0 | 0/29 | 280/280 |
| qaoa_measure6 | 6 | line8 | 280 | 248 | 29 | 29/29 | 280/280 |
| qaoa_measure6 | 6 | ring8 | 280 | 276 | 29 | 29/29 | 280/280 |
| qaoa_measure6 | 6 | grid2x3 | 280 | 266 | 29 | 29/29 | 280/280 |
| qaoa_measure6 | 6 | grid2x4 | 280 | 277 | 29 | 29/29 | 280/280 |
| qaoa_measure6 | 6 | heavyhex19 | 280 | 280 | 29 | 29/29 | 280/280 |
| midcircuit_if6 | 6 | line8 | 280 | 279 | 29 | 29/29 | 280/280 |
| midcircuit_if6 | 6 | ring8 | 280 | 276 | 29 | 29/29 | 280/280 |
| midcircuit_if6 | 6 | grid2x3 | 280 | 280 | 29 | 29/29 | 280/280 |
| midcircuit_if6 | 6 | grid2x4 | 280 | 280 | 29 | 29/29 | 280/280 |
| midcircuit_if6 | 6 | heavyhex19 | 280 | 280 | 29 | 29/29 | 280/280 |
| if_else_fans5 | 5 | line8 | 280 | 266 | 29 | 29/29 | 280/280 |
| if_else_fans5 | 5 | ring8 | 280 | 273 | 29 | 29/29 | 280/280 |
| if_else_fans5 | 5 | grid2x3 | 280 | 226 | 29 | 29/29 | 280/280 |
| if_else_fans5 | 5 | grid2x4 | 280 | 279 | 29 | 29/29 | 280/280 |
| if_else_fans5 | 5 | heavyhex19 | 280 | 280 | 29 | 29/29 | 280/280 |
| **All** | | | **21,280** | **19,167** | **1,914** | **1914/2204** | **21,280/21,280** |

## transpile, optimization levels 2 and 3

| Circuit | Map | L2 correct | L2 distinct | L3 correct | L3 distinct | Inputs checked |
|---|---|---|---|---|---|---|
| qaoa_complete6 | line8 | 8/8 | 7 | 8/8 | 7 | all basis states |
| qaoa_complete6 | ring8 | 8/8 | 8 | 8/8 | 8 | all basis states |
| qaoa_complete6 | grid2x3 | 8/8 | 7 | 8/8 | 8 | all basis states |
| qaoa_complete6 | grid2x4 | 8/8 | 7 | 8/8 | 8 | all basis states |
| qaoa_complete6 | heavyhex19 | 8/8 | 8 | 8/8 | 8 | all basis states |
| qaoa_cube8 | line8 | 8/8 | 7 | 8/8 | 7 | all basis states |
| qaoa_cube8 | ring8 | 8/8 | 8 | 8/8 | 8 | all basis states |
| qaoa_cube8 | grid2x4 | 8/8 | 6 | 8/8 | 6 | all basis states |
| qaoa_cube8 | heavyhex19 | 8/8 | 8 | 8/8 | 8 | all basis states |
| ising_lattice2x4 | line8 | 8/8 | 3 | 8/8 | 3 | all basis states |
| ising_lattice2x4 | ring8 | 8/8 | 6 | 8/8 | 6 | all basis states |
| ising_lattice2x4 | grid2x4 | 8/8 | 1 | 8/8 | 1 | all basis states |
| ising_lattice2x4 | heavyhex19 | 8/8 | 3 | 8/8 | 2 | all basis states |
| cx_fan_control7 | line8 | 8/8 | 7 | 8/8 | 7 | all basis states |
| cx_fan_control7 | ring8 | 8/8 | 8 | 8/8 | 7 | all basis states |
| cx_fan_control7 | grid2x4 | 8/8 | 8 | 8/8 | 8 | all basis states |
| cx_fan_control7 | heavyhex19 | 8/8 | 8 | 8/8 | 8 | all basis states |
| cx_fan_target7 | line8 | 8/8 | 8 | 8/8 | 8 | all basis states |
| cx_fan_target7 | ring8 | 8/8 | 8 | 8/8 | 7 | all basis states |
| cx_fan_target7 | grid2x4 | 8/8 | 8 | 8/8 | 8 | all basis states |
| cx_fan_target7 | heavyhex19 | 8/8 | 8 | 8/8 | 8 | all basis states |
| cx_fans_mixed6 | line8 | 8/8 | 7 | 8/8 | 7 | all basis states |
| cx_fans_mixed6 | ring8 | 8/8 | 7 | 8/8 | 8 | all basis states |
| cx_fans_mixed6 | grid2x3 | 8/8 | 8 | 8/8 | 8 | all basis states |
| cx_fans_mixed6 | grid2x4 | 8/8 | 4 | 8/8 | 6 | all basis states |
| cx_fans_mixed6 | heavyhex19 | 8/8 | 6 | 8/8 | 6 | all basis states |
| qft_cp8 | line8 | 8/8 | 7 | 8/8 | 8 | all basis states |
| qft_cp8 | ring8 | 8/8 | 8 | 8/8 | 8 | all basis states |
| qft_cp8 | grid2x4 | 8/8 | 8 | 8/8 | 8 | all basis states |
| qft_cp8 | heavyhex19 | 8/8 | 8 | 8/8 | 7 | all basis states |
| qft_cu1_6 | line8 | 8/8 | 7 | 8/8 | 7 | all basis states |
| qft_cu1_6 | ring8 | 8/8 | 8 | 8/8 | 8 | all basis states |
| qft_cu1_6 | grid2x3 | 8/8 | 8 | 8/8 | 8 | all basis states |
| qft_cu1_6 | grid2x4 | 8/8 | 8 | 8/8 | 8 | all basis states |
| qft_cu1_6 | heavyhex19 | 8/8 | 8 | 8/8 | 8 | all basis states |
| diag_phase_net8 | line8 | 8/8 | 6 | 8/8 | 6 | all basis states |
| diag_phase_net8 | ring8 | 8/8 | 8 | 8/8 | 8 | all basis states |
| diag_phase_net8 | grid2x4 | 8/8 | 8 | 8/8 | 8 | all basis states |
| diag_phase_net8 | heavyhex19 | 8/8 | 8 | 8/8, 1 up to phase | 8 | all: 15, random: 1 |
| trotter_heisenberg6 | line8 | 8/8 | 2 | 8/8 | 2 | all basis states |
| trotter_heisenberg6 | ring8 | 8/8 | 6 | 8/8 | 6 | all basis states |
| trotter_heisenberg6 | grid2x3 | 8/8 | 1 | 8/8 | 1 | all basis states |
| trotter_heisenberg6 | grid2x4 | 8/8 | 1 | 8/8 | 1 | all basis states |
| trotter_heisenberg6 | heavyhex19 | 8/8 | 7 | 8/8 | 7 | all basis states |
| trotter_tfim_cube8 | line8 | 8/8 | 7 | 8/8 | 7 | all basis states |
| trotter_tfim_cube8 | ring8 | 8/8 | 8 | 8/8 | 8 | all basis states |
| trotter_tfim_cube8 | grid2x4 | 8/8 | 6 | 8/8 | 6 | all basis states |
| trotter_tfim_cube8 | heavyhex19 | 8/8 | 8 | 8/8 | 8 | all basis states |
| random8 | line8 | 8/8 | 8 | 8/8 | 7 | all basis states |
| random8 | ring8 | 8/8 | 8 | 8/8 | 8 | all basis states |
| random8 | grid2x4 | 8/8 | 8 | 8/8 | 8 | all basis states |
| random8 | heavyhex19 | 8/8, 2 up to phase | 8 | 8/8, 2 up to phase | 8 | all: 15, random: 1 |
| random_commuting8 | line8 | 8/8 | 8 | 8/8 | 8 | all basis states |
| random_commuting8 | ring8 | 8/8 | 8 | 8/8 | 8 | all basis states |
| random_commuting8 | grid2x4 | 8/8 | 8 | 8/8 | 8 | all basis states |
| random_commuting8 | heavyhex19 | 8/8 | 8 | 8/8 | 8 | all basis states |
| su4_blocks6 | line8 | 8/8 | 7 | 8/8 | 8 | all basis states |
| su4_blocks6 | ring8 | 8/8 | 8 | 8/8 | 8 | all basis states |
| su4_blocks6 | grid2x3 | 8/8 | 7 | 8/8 | 7 | all basis states |
| su4_blocks6 | grid2x4 | 8/8 | 6 | 8/8 | 6 | all basis states |
| su4_blocks6 | heavyhex19 | 8/8 | 5 | 8/8 | 5 | all basis states |
| qaoa_measure6 | line8 | 8/8 | 5 | 8/8 | 4 | all basis states |
| qaoa_measure6 | ring8 | 8/8 | 8 | 8/8 | 8 | all basis states |
| qaoa_measure6 | grid2x3 | 8/8 | 8 | 8/8 | 8 | all basis states |
| qaoa_measure6 | grid2x4 | 8/8 | 8 | 8/8 | 8 | all basis states |
| qaoa_measure6 | heavyhex19 | 8/8 | 7 | 8/8 | 6 | all basis states |
| midcircuit_if6 | line8 | 8/8 | 8 | 8/8 | 8 | all basis states |
| midcircuit_if6 | ring8 | 8/8 | 8 | 8/8 | 8 | all basis states |
| midcircuit_if6 | grid2x3 | 8/8 | 8 | 8/8 | 8 | all basis states |
| midcircuit_if6 | grid2x4 | 8/8 | 8 | 8/8 | 8 | all basis states |
| midcircuit_if6 | heavyhex19 | 8/8 | 8 | 8/8 | 8 | all basis states |
| if_else_fans5 | line8 | 8/8 | 8 | 8/8 | 8 | all basis states |
| if_else_fans5 | ring8 | 8/8 | 8 | 8/8 | 8 | all basis states |
| if_else_fans5 | grid2x3 | 8/8 | 8 | 8/8 | 8 | all basis states |
| if_else_fans5 | grid2x4 | 8/8 | 8 | 8/8 | 8 | all basis states |
| if_else_fans5 | heavyhex19 | 8/8 | 8 | 8/8 | 8 | all basis states |
| **All** | | | | | | **1,216/1,216 correct** |

## Already-mapped circuits

Every two-qubit gate is already on a coupling edge under the trivial layout, so no trial may reorder anything (the no-swap rule). trials=1 and trials=8, each seed. The first three are the circuits of test_trivial_with_target and of the change's two new tests; the control-flow one is compared with the seed-0 output, as in its test.

| Circuit | Map | Routings | Unchanged | Distinct outputs | Correct |
|---|---|---|---|---|---|
| test_trivial_with_target | ring5 | 512 | 512 | 1 | 512/512 |
| trivial_commuting_ring5 | ring5 | 512 | 512 | 1 | 512/512 |
| trivial_commuting_if_ring5 | ring5 | 512 | 512 | 1 | 512/512 |
| trivial_rzz_ring8 | ring8 | 512 | 512 | 1 | 512/512 |

## Self-checks

Each negative control breaks something on purpose and passes only if the check catches it.

- the simulator gives Operator's matrix for every input circuit without measurements (14/14): PASS
- the per-outcome matrices of every circuit with measurements sum to the identity, sum K^dagger K = I (3/3): PASS
- an extra X after routing fails the check: PASS
- a changed global phase fails the check: PASS
- ignoring the final layout fails the check: PASS
- ignoring the final layout fails Operator.from_circuit too: PASS
- an extra X on a routed circuit with measurements fails the check: PASS
- an extra X on an ancilla of a transpiled output (qaoa_complete6, ring8) fails the check: PASS
- moving H past a CX on its control fails the comparison: PASS
- swapping two CX that share a control passes the comparison: PASS
- and the reorder detector flags that swap: PASS
- Operator.from_circuit agrees with the main check: 354/354 outputs

## Which seeds ran a commuting trial

SabreSwap(seed=s, trials=1) routes one trial whose 64-bit seed is the first output of Pcg64Mcg::seed_from_u64(s); it is a commuting trial when (trial_seed >> 57) & 31 == 31. The script re-implements that generator (a model) and uses it only if the observed reorders confirm it.

- variant state|1: marks 5 of 256 seeds; of the 5 seeds that gave a reordered output, 5 are marked and 0 are not.
- variant state|3: marks 8 of 256 seeds; of the 5 seeds that gave a reordered output, 2 are marked and 3 are not.

Confirmed (variant state|1): every reordered output came from a marked seed. 24 more marked seeds were then routed on every (circuit, map); the column 'Reordered on commuting-trial seeds' counts those and the marked seeds in range.

## Against the base build

Fingerprints of the base build: Qiskit 2.6.0.dev0 (main 1298f96 (bpc baseline build)), run 2026-12-01T10:44:29+00:00.

- SabreSwap, same seed on both builds: 330 of 19456 outputs differ.
- Of those, on commuting-trial seeds: 330; on plain seeds: 0 (plain trials should be unchanged, so this should be 0; it is not 0 if the base build is not this change's base).
- transpile, same seed: 801 of 1216 outputs differ.

## Scope

Correctness of the routed outputs of these circuits, maps and seeds; not a general proof. SabreSwap runs use one trial per seed, so on average 1 seed in 32 runs a commuting trial, the change's own rate (see 'Which seeds ran a commuting trial' for this run's count); plain trials are checked too. transpile runs use the presets' trial counts and selection. The circuits are small (at most 8 qubits) so that every output can be checked exactly; the benchmark results are in the benchpress-compare reports.
