# Sabre routes commuting gates in their written order and spends swaps and depth to keep an order that does not matter

## Summary

Sabre's routing DAG keeps the gates on each qubit in the order they are written. When consecutive gates on a qubit
commute (for example two `cz` or `rzz` gates that share a qubit, or two `cx` gates that share a control), the
circuit does not need that order. Sabre still enforces it.

Only the first unrouted gate on each qubit can be in the front layer. So Sabre inserts swaps to route that gate
first, even when a later gate on the same qubit commutes with it and is already adjacent, or closer. Circuits with
long runs of commuting two-qubit gates (Trotterized Hamiltonians, QAOA cost layers, the controlled-phase ladders of
QFT and phase estimation) pay for this in swaps and in two-qubit depth.

## Where it happens

1. **The routing DAG** (`crates/transpiler/src/passes/sabre/dag.rs`, `SabreDAG::from_dag`). It keeps the last node
   seen on each wire (`wire_pos`) and makes every new node depend on the last node of each wire it touches. That is
   the written order. Commutation is never checked.
2. **The front layer** (`crates/transpiler/src/passes/sabre/layer.rs`, and `State::begin` / `State::update_route` in
   `route.rs`). A node enters the front layer only when all its predecessors are routed, and a `Layer` holds at most
   one gate per qubit. The swap scoring therefore sees only the first unrouted gate on each qubit. Commuting gates
   behind it wait, and count at most in the lookahead part of the score.

A small example. Qubit 0 has `cz(0, 3)` and then `cz(0, 1)`. On the device, 0 and 1 are adjacent and 3 is far. The
two gates commute (both are diagonal). Sabre must first bring 0 and 3 together. `cz(0, 1)` waits, although it could
have been applied at once, and after the swaps 0 and 1 may no longer be adjacent.

## Impact

The families with runs of commuting two-qubit gates are the ones that lose. Measured with benchpress-compare
(full profile, 852 cases, 3 seeds) against main `1298f96`, the proposed change (route groups of commuting gates in
any order, in 1 of 32 routing trials) gives:

| Family | D2 | N2 |
|---|---|---|
| F6 Spin/lattice simulation and quantum walks | **0.8210** | 0.9717 |
| F1 Fourier, phase estimation and factoring | 0.9756 | 0.9894 |
| F5 Combinatorial optimization | 0.9766 | 0.9875 |
| F3 Boolean, oracle, hub and parity-check circuits | 0.9950 | 0.9970 |
| F2, F4, F7, F8 | 0.9992 – 1.0018 | 0.9999 – 1.0005 |
| **All** | **0.9694** | **0.9932** |

- The largest single gains are 2D-lattice Hamiltonians: D2 0.3248 for `ham_graph-2D-triag-pbc` (13×13) and 0.3361
  for `ham_graph-2D-grid-nonpbc` (5×15), per circuit.
- Wide circuits (65–133 qubits) gain the most: D2 0.9465.
- Families without long commuting runs (F2, F4, F7, F8) move by less than 0.2%.

Details are in `design/validation-report.md`.

## Proposed change

Give Sabre a second, commutation-aware form of the routing DAG, and route it in a small share of the routing trials.

- On each wire, consecutive gates that all commute with one common single-qubit Pauli on that wire form a group. The
  members of a group may be routed in any order. Commutation is computed from the gate matrices. No gate is
  rewritten; only the order of commuting gates changes.
- A group holds at most 6 members per wire. A member is one node of the routing DAG: a gate, or a run of gates on
  one pair merged into one node.
- 1 in 32 routing trials (chosen by seed bits) route this form. The other trials and the layout search are
  unchanged, and the existing trial selection decides which trial wins.
- Ready gates that collide on a qubit wait in a per-qubit deferred list; the gate whose qubits are closer goes
  first.
- A trial keeps the plain form when the circuit needs no swap under its initial layout, so an already-mapped
  circuit comes back unchanged.

Why only 1 in 32: where nearly every gate commutes, a commuting trial's front layer is nearly full and the trial
costs several plain ones. A quarter or a sixteenth of the trials made whole compiles of all-commuting Hamiltonian
circuits more than 20% slower, in the EAT agents' own timing on their 44-circuit evolve panel.

On by default, no new API.

## Scope / non-goals

- Confined to the Sabre pass: 2 Rust files (`dag.rs`, `route.rs`) and tests. No change to the heuristic scores, to
  which swaps are considered, to the layout search, or to any preset pass manager.
- Not a general commutation-aware router: only consecutive gates on a wire, at most 6 per group, and only in 1 of
  32 trials.
- Not a cancellation or resynthesis pass: no gate is changed, merged into another gate, or removed.

## Acceptance

- The routed circuit implements the same unitary (only commuting gates are reordered); every two-qubit gate is on a
  coupling-map edge; the output is deterministic for a fixed seed.
- An already-mapped circuit comes back unchanged for every seed (`test_trivial_with_target`, plus new seed-sweep
  tests).
- Lower two-qubit depth on the benchmark, two-qubit gate count not worse, and no case with N2 above 1.05×.
- A small compile-time cost, measured with benchpress_timing.

Proposed PR: branch `sabre-commuting-groups-on-main` (commit `30bae05765` on main `1298f960b7`).
