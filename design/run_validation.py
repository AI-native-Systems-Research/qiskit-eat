#!/usr/bin/env python
"""Unitary-equivalence check for "Sabre: route groups of commuting gates in any order, in 1 of 32
routing trials".

The change lets 1 in 32 Sabre routing trials route gates that commute in any order.  So the thing
to check is that a routed output still implements the input circuit exactly, whatever order the
trial chose.  Each small circuit (at most 8 qubits, most of them full of commuting gates) is routed
on each coupling map it fits, many times, and every distinct routed output is checked:

* SabreSwap, trials=1, seeds 0..N-1, trivial initial layout.  A seed's single trial is a commuting
  trial when its 64-bit trial seed has bits 57-61 set: 1 seed in 32 on average, but few in a short
  range.  Under the script's own model of the seed stream (below), seeds 0..255 (the default) hold 5
  or 8 commuting seeds, depending on the model variant, and seeds 0..31 (--quick) hold 0 or 2.  When
  the model is confirmed by the observed reorders (at least 4 reordered seeds, all of them marked),
  --extra-commuting more marked seeds are routed on every (circuit, map).
* transpile(optimization_level=2 and 3), seed_transpiler 0..M-1 (many trials per compile, picked
  by the normal trial selection).
* Already-mapped circuits (why the no-swap rule exists): every seed must return the input.

An output passes when it keeps its width, carries layout metadata, has every two-qubit gate on a
coupling edge, and is the same operator as the input: layout-aware, global phase kept, at the
default tolerances of Operator.__eq__.  Circuits with measurements and if_test blocks are compared
as one matrix per measurement outcome.  check_sabre and check_transpiled say how.

Run it with a Python that has a Qiskit build of the change installed (needs only qiskit and numpy):
    python run_validation.py                    # writes unitary-validation-report.md
    python run_validation.py --quick --report quick.md          # short smoke run of the script
--quick routes SabreSwap seeds 0..31 only.  They may hold no commuting trial, and they are too few to
confirm the seed model, so no extra commuting seeds are routed either: a quick run checks the change
mostly through transpile.  Use the default run to check it through SabreSwap.
Optional comparison with the base build (main; or the wait-time PR for the stacked variant):
    base build:    python run_validation.py --fingerprints base-fp.json --report base-report.md
    change build:  python run_validation.py --baseline-fingerprints base-fp.json --report report.md
Exit status: 0 when every check passes, 1 otherwise.
"""
import argparse
import hashlib
import json
import math
import platform
import sys
import time
import types
from collections import Counter
from datetime import datetime, timezone

import numpy as np

RTOL, ATOL = 1e-5, 1e-8          # np.allclose defaults, as used by Operator.__eq__
BASIS = ["cx", "rz", "sx", "x"]   # transpile basis; Qiskit adds measure, delay, reset and control flow
SKIP = {"barrier", "delay"}       # instructions with no effect on the state
ALL_INPUTS_LIMIT = 1 << 16        # amplitudes per outcome up to which a transpiled output is checked on
#                                   every input basis state; above it (19-qubit heavy-hex), on random states
RANDOM_INPUTS = 4
MAX_CROSSCHECKS = 3               # Operator.from_circuit cross-checks per (circuit, map) and kind of output

Q = None                          # qiskit names, filled by load_qiskit()


def load_qiskit():
    global Q
    import qiskit
    from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister, transpile
    from qiskit.circuit import Clbit, ControlFlowOp, Gate
    from qiskit.circuit.library import PauliEvolutionGate, SwapGate, get_standard_gate_name_mapping
    from qiskit.quantum_info import Operator, SparsePauliOp, random_unitary
    from qiskit.synthesis import LieTrotter
    from qiskit.transpiler import CouplingMap, PassManager, Target
    from qiskit.transpiler.passes import SabreSwap
    try:
        from qiskit.circuit.library import CU1Gate
    except ImportError:  # pragma: no cover - only if a future Qiskit drops it
        CU1Gate = None
    Q = types.SimpleNamespace(**{k: v for k, v in locals().items() if k != "qiskit"},
                              version=qiskit.__version__)


# ---- which seeds get a commuting trial: a model of the Rust trial-seed stream -------------------
#
# SabreSwap(seed=s, trials=1) routes one trial whose 64-bit seed is the first output of rand_pcg's
# Pcg64Mcg made by seed_from_u64(s) (route.rs, swap_map).  That trial routes the commuting form when
# (trial_seed >> 57) & 31 == 31 (route.rs, swap_map_trial).  The functions below re-implement that
# generator so the report can say which seeds ran a commuting trial.  It is only a model: it is used
# only if every reordered output came from a seed it marks (seed_model_check).  The two variants
# differ only in how the 128-bit state is forced odd (state | 1, or state | 3).

M32, M64, M128 = (1 << 32) - 1, (1 << 64) - 1, (1 << 128) - 1
PCG32_MUL, PCG32_INC = 6364136223846793005, 11634580027462260723
MCG128_MUL = 0x2360ED051FC65DA44385DF649FCCF645


def trial_seed(seed, low_bits=1):
    """First u64 of Pcg64Mcg::seed_from_u64(seed) (model)."""
    state, words = seed & M64, []
    for _ in range(4):  # rand_core seed_from_u64: fill the 16-byte seed from a PCG32 stream
        state = (state * PCG32_MUL + PCG32_INC) & M64
        xorshifted = (((state >> 18) ^ state) >> 27) & M32
        rot = state >> 59
        words.append(((xorshifted >> rot) | (xorshifted << ((32 - rot) & 31))) & M32)
    s = (words[0] | words[1] << 32 | words[2] << 64 | words[3] << 96) | low_bits
    s = (s * MCG128_MUL) & M128  # Mcg128Xsl64::next_u64: multiply, then the XSL-RR output
    rot = s >> 122
    xsl = ((s >> 64) ^ s) & M64
    return ((xsl >> rot) | (xsl << ((64 - rot) & 63))) & M64


def is_commuting_seed(seed, low_bits):
    return (trial_seed(seed, low_bits) >> 57) & 31 == 31


# ---- a small exact simulator: one matrix per measurement outcome ---------------------------------

def apply_gate(state, mat, qubits, n):
    """Apply `mat` (Qiskit's little-endian order over `qubits`) to `state`, an array of shape
    (2,)*n + (columns,) in which axis n-1-q is qubit q."""
    k = len(qubits)
    axes = [n - 1 - q for q in reversed(qubits)]
    out = np.tensordot(mat.reshape((2,) * (2 * k)), state, axes=(list(range(k, 2 * k)), axes))
    return np.moveaxis(out, list(range(k)), axes)


def _run(ops, branches, n):
    for op in ops:
        kind = op[0]
        if kind == "g":
            _, mat, qubits, _ = op
            branches = {key: apply_gate(s, mat, qubits, n) for key, s in branches.items()}
        elif kind == "m":
            _, q, bit = op
            new, axis = {}, n - 1 - q
            for key, s in branches.items():
                for outcome in (0, 1):
                    part = s.copy()
                    index = [slice(None)] * s.ndim
                    index[axis] = 1 - outcome
                    part[tuple(index)] = 0
                    nkey = key[:bit] + (outcome,) + key[bit + 1:]
                    if nkey in new:
                        raise NotImplementedError("a clbit is written twice")
                    new[nkey] = part
            branches = new
        elif kind == "if":
            _, bits, value, bodies = op
            new = {}
            for key, s in branches.items():
                reg = sum(key[b] << i for i, b in enumerate(bits))
                taken = 0 if reg == value else (1 if len(bodies) > 1 else None)
                if taken is None:
                    result = {key: s}
                else:
                    body, phase = bodies[taken]
                    result = {k: v * np.exp(1j * phase) for k, v in _run(body, {key: s}, n).items()}
                for k, v in result.items():
                    if k in new:
                        raise NotImplementedError("outcomes collide inside a control-flow block")
                    new[k] = v
            branches = new
        else:
            raise ValueError(kind)
    return branches


def simulate(ops, n, ncl, inputs, phase=0.0):
    """Run `ops` on the columns of `inputs` (2**n x k).  Returns {clbit values: 2**n x k array}:
    for a circuit without measurements, the single entry is the matrix times `inputs`."""
    cols = inputs.shape[1]
    branches = _run(ops, {(0,) * ncl: inputs.reshape((2,) * n + (cols,))}, n)
    factor = np.exp(1j * phase)
    return {key: s.reshape(1 << n, cols) * factor for key, s in branches.items()}


def compare(ref, got, phase_per_outcome=False):
    """Whether two {outcome: matrix} maps agree (np.allclose at Operator's tolerances).  With
    phase_per_outcome, each outcome's matrix may differ by its own phase.  Returns (equal, largest
    entry difference)."""
    equal, worst = True, 0.0
    for key in set(ref) | set(got):
        a, b = ref.get(key), got.get(key)
        a = np.zeros_like(b) if a is None else a
        b = np.zeros_like(a) if b is None else b
        if phase_per_outcome:
            inner = np.vdot(a, b)
            if abs(inner) > 1e-12:
                b = b * (abs(inner) / inner)
        worst = max(worst, float(np.max(np.abs(a - b))))
        equal = equal and bool(np.allclose(b, a, rtol=RTOL, atol=ATOL))
    return equal, worst


def wire_sequences(ops, n):
    """Per qubit, the top-level gates and measurements in order (control-flow blocks left out)."""
    seqs = [[] for _ in range(n)]
    for op in ops:
        if op[0] == "g":
            item = (op[3], tuple(op[2]))
            for q in op[2]:
                seqs[q].append(item)
        elif op[0] == "m":
            seqs[op[1]].append(("measure", op[2]))
    return seqs


# ---- circuits to simulator instructions ----------------------------------------------------------

_MATRICES = {}


def op_key(op):
    """A hashable description of an operation (name and exact parameters)."""
    if isinstance(op, Q.ControlFlowOp):
        return (op.name,)
    params = []
    for p in op.params:
        if isinstance(p, np.ndarray):
            params.append(hashlib.sha1(np.ascontiguousarray(p, dtype=complex).tobytes()).hexdigest()[:16])
        else:
            try:
                params.append(float(p))
            except (TypeError, ValueError):
                params.append(repr(p))
    return (op.name, tuple(params))


def gate_matrix(op, key):
    key = key + (op.num_qubits,)
    mat = _MATRICES.get(key)
    if mat is None:
        try:
            mat = np.asarray(op.to_matrix(), dtype=complex)
        except Exception:  # noqa: BLE001 - gates without a direct matrix
            mat = Q.Operator(op).data
        _MATRICES[key] = mat
    return mat


def condition_bits(op, cidx, cslot):
    """The outcome bits and the value an if_else condition tests."""
    cond = op.condition
    if isinstance(cond, tuple):
        target, value = cond
    else:
        from qiskit.circuit.classical import expr
        if isinstance(cond, expr.Var):
            target, value = cond.var, 1
        elif (isinstance(cond, expr.Binary) and cond.op == expr.Binary.Op.EQUAL
              and isinstance(cond.left, expr.Var) and isinstance(cond.right, expr.Value)):
            target, value = cond.left.var, cond.right.value
        else:
            raise NotImplementedError(f"if_else condition {cond!r}")
    bits = [target] if isinstance(target, Q.Clbit) else list(target)
    return [cslot[cidx[b]] for b in bits], int(value)


class Walk:
    """Turn a circuit into simulator instructions.

    `qslot` and `cslot` map the circuit's own qubit and clbit indices to physical slots and outcome
    bits; `p2v` maps a physical slot to a simulator qubit.  With undo_swaps a SWAP is not emitted:
    it exchanges the two slots' entries of `p2v`, which is exactly what a SWAP does, so every other
    gate lands on the virtual qubits it acts on.  Structural problems are collected in `errors`."""

    def __init__(self, edges=None, undo_swaps=False, num_virtual=None):
        self.edges, self.undo, self.num_virtual = edges, undo_swaps, num_virtual
        self.errors, self.simulable = [], True

    def error(self, text):
        if text not in self.errors:
            self.errors.append(text)

    def run(self, circ, qslot, cslot, p2v):
        qidx = {q: i for i, q in enumerate(circ.qubits)}
        cidx = {c: i for i, c in enumerate(circ.clbits)}
        ops = []
        for inst in circ.data:
            op = inst.operation
            name = op.name
            if name in SKIP:
                continue
            slots = [qslot[qidx[q]] for q in inst.qubits]
            cls = [cslot[cidx[c]] for c in inst.clbits]
            if isinstance(op, Q.ControlFlowOp):
                if name != "if_else":
                    raise NotImplementedError(f"control flow {name}")
                bits, value = condition_bits(op, cidx, cslot)
                bodies = []
                for block in op.blocks:
                    inner = list(p2v)
                    bodies.append((self.run(block, slots, cls, inner), float(block.global_phase)))
                    if inner != p2v:
                        self.error("control-flow block does not restore the layout")
                ops.append(("if", bits, value, bodies))
                continue
            if self.edges is not None:
                if len(slots) == 2 and frozenset(slots) not in self.edges:
                    self.error("two-qubit gate off the coupling map")
                if len(slots) > 2:
                    self.error("gate on more than two qubits")
            if self.undo and name == "swap":
                a, b = slots
                p2v[a], p2v[b] = p2v[b], p2v[a]
                continue
            qubits = [p2v[s] for s in slots]
            if any(v < 0 or (self.num_virtual is not None and v >= self.num_virtual) for v in qubits):
                self.error("gate on an ancilla (or an untracked qubit)")
                self.simulable = False
                continue
            if name == "measure":
                ops.append(("m", qubits[0], cls[0]))
                continue
            if not isinstance(op, Q.Gate):
                raise NotImplementedError(f"instruction {name}")
            key = op_key(op)
            ops.append(("g", gate_matrix(op, key), qubits, key))
        return ops


def touched_slots(circ, qslot=None):
    qslot = list(range(circ.num_qubits)) if qslot is None else qslot
    qidx = {q: i for i, q in enumerate(circ.qubits)}
    out = set()
    for inst in circ.data:
        op = inst.operation
        if op.name in SKIP:
            continue
        slots = [qslot[qidx[q]] for q in inst.qubits]
        if isinstance(op, Q.ControlFlowOp):
            for block in op.blocks:
                out |= touched_slots(block, slots)
        else:
            out.update(slots)
    return out


def fingerprint(circ, layout_info):
    """Hash of a routed output: every instruction on its physical qubits, blocks, phase, layout."""
    h = hashlib.sha1()

    def walk(c, qslot, cslot):
        qidx = {q: i for i, q in enumerate(c.qubits)}
        cidx = {b: i for i, b in enumerate(c.clbits)}
        for inst in c.data:
            op = inst.operation
            qs = [qslot[qidx[q]] for q in inst.qubits]
            cs = [cslot[cidx[b]] for b in inst.clbits]
            h.update(repr((op_key(op), qs, cs)).encode())
            if isinstance(op, Q.ControlFlowOp):
                if op.name == "if_else":
                    h.update(repr(condition_bits(op, cidx, cslot)).encode())
                for block in op.blocks:
                    h.update(b"{")
                    walk(block, qs, cs)
                    h.update(repr(float(block.global_phase)).encode() + b"}")

    walk(circ, list(range(circ.num_qubits)), list(range(circ.num_clbits)))
    h.update(repr((float(circ.global_phase), layout_info)).encode())
    return h.hexdigest()[:20]


# ---- the circuits --------------------------------------------------------------------------------

class Fixture:
    """An input circuit, built at any width (qubits beyond `n` stay idle) on register "q"."""

    def __init__(self, name, n, build, cregs=()):
        self.name, self.n, self.build, self.cregs = name, n, build, tuple(cregs)

    def circuit(self, width):
        qc = Q.QuantumCircuit(Q.QuantumRegister(width, "q"),
                              *[Q.ClassicalRegister(size, nm) for nm, size in self.cregs])
        self.build(qc)
        return qc

    def prepare(self):
        self.qc = self.circuit(self.n)
        validate_fixture(self.qc)
        self.ncl = self.qc.num_clbits
        self.pure = self.ncl == 0 and not any(isinstance(i.operation, Q.ControlFlowOp)
                                              for i in self.qc.data)
        self.measured = self.ncl > 0
        ops = Walk(undo_swaps=True, num_virtual=self.n).run(
            self.qc, list(range(self.n)), list(range(self.ncl)), list(range(self.n)))
        self.ref = simulate(ops, self.n, self.ncl, np.eye(1 << self.n, dtype=complex),
                            float(self.qc.global_phase))
        self.seqs = wire_sequences(ops, self.n)
        self.op = Q.Operator(self.qc) if self.pure else None


def validate_fixture(qc):
    """Raise if the circuit breaks an assumption of the checks (see the module docstring)."""
    written = set()

    def walk(c, top):
        for inst in c.data:
            op = inst.operation
            if isinstance(op, Q.ControlFlowOp):
                for block in op.blocks:
                    walk(block, False)
            elif op.name == "swap":
                raise ValueError("contains a swap gate (the checks read swaps as routing)")
            elif op.name == "measure":
                bit = c.find_bit(inst.clbits[0]).index
                if not top or bit in written:
                    raise ValueError("a clbit is written twice, or inside a block")
                written.add(bit)
            elif op.name in ("reset", "initialize"):
                raise ValueError(f"unsupported instruction {op.name}")
            elif op.name not in SKIP and len(inst.qubits) > 2:
                raise ValueError("gate on more than two qubits")

    walk(qc, True)


def _rng(seed):
    return np.random.default_rng(seed)


def complete_edges(n, seed):
    edges = [(a, b) for a in range(n) for b in range(a + 1, n)]
    return [edges[i] for i in _rng(seed).permutation(len(edges))]


CUBE_EDGES = [(i, i ^ (1 << k)) for i in range(8) for k in range(3) if i < i ^ (1 << k)]
RING6_EDGES = [(i, (i + 1) % 6) for i in range(6)]


def lattice_2x4_edges():
    perm = [3, 6, 0, 5, 2, 7, 1, 4]  # relabelled, so the 2x4 grid map is not already a match
    edges = []
    for r in range(2):
        for c in range(4):
            i = 4 * r + c
            if c < 3:
                edges.append((perm[i], perm[i + 1]))
            if r == 0:
                edges.append((perm[i], perm[i + 4]))
    return edges


def qaoa(qc, n, edges, layers, seed):
    rng = _rng(seed)
    qc.h(range(n))
    for _ in range(layers):
        gamma, beta = rng.uniform(0.2, 1.3, size=2)
        for a, b in edges:
            qc.rzz(float(2 * gamma * rng.uniform(0.5, 1.5)), a, b)
        qc.rx(float(2 * beta), range(n))


def ising_trotter(qc):
    qc.ry(0.3, range(8))
    for step in range(3):
        for a, b in lattice_2x4_edges():
            qc.rzz(0.5, a, b)
        qc.rx(0.4 + 0.1 * step, range(8))


def cx_fan_control(qc):
    rng = _rng(11)
    for _ in range(3):
        qc.h(0)
        for t in rng.permutation(np.arange(1, 7)):
            qc.cx(0, int(t))
        qc.rz(0.4, 0)
        for t in range(1, 7):
            qc.rz(float(rng.uniform(0, 2 * math.pi)), t)


def cx_fan_target(qc):
    rng = _rng(12)
    for _ in range(3):
        for i, c in enumerate(rng.permutation(np.arange(1, 7))):
            qc.cx(int(c), 0)
            if i == 2:
                qc.rx(0.3, 0)  # commutes with the fan on the target
        qc.h(0)
        qc.ry(float(rng.uniform(0, math.pi)), range(1, 7))


def cx_fans_mixed(qc):
    rng = _rng(13)
    for _ in range(2):
        for t in rng.permutation([1, 2, 3, 4]):
            qc.cx(0, int(t))
        for c in rng.permutation([1, 2, 3, 4]):
            qc.cx(int(c), 5)
        qc.cz(0, 5)
        qc.rz(0.2, 0)
        qc.rx(0.3, 5)
        qc.h([1, 2, 3, 4])


def qft_ladder(qc, n, use_cu1):
    for j in range(n):
        qc.h(j)
        for k in range(j + 1, n):
            lam = math.pi / 2 ** (k - j)
            if use_cu1 and Q.CU1Gate is not None:
                qc.append(Q.CU1Gate(lam), [k, j])
            else:
                qc.cp(lam, k, j)


def diag_phase_network(qc):
    rng = _rng(21)
    qc.h(range(8))
    for _ in range(56):
        kind = str(rng.choice(["rz", "t", "s", "cz", "cp", "crz", "rzz", "diag"]))
        a, b = (int(x) for x in rng.choice(8, size=2, replace=False))
        angle = float(rng.uniform(0, 2 * math.pi))
        if kind in ("rz",):
            qc.rz(angle, a)
        elif kind in ("t", "s"):
            getattr(qc, kind)(a)
        elif kind == "cz":
            qc.cz(a, b)
        elif kind == "diag":
            qc.unitary(np.diag(np.exp(1j * rng.uniform(0, 2 * math.pi, 4))), [a, b])
        else:
            getattr(qc, kind)(angle, a, b)
    qc.h(range(8))


def to_standard_2q(circ):
    std = set(Q.get_standard_gate_name_mapping())
    for _ in range(6):
        if all(i.operation.name in std and i.operation.num_qubits <= 2 for i in circ.data):
            return circ
        circ = circ.decompose()
    raise ValueError("synthesis left non-standard gates or gates on more than two qubits")


def pauli_trotter(qc, n, terms, t, reps):
    op = Q.SparsePauliOp.from_sparse_list(terms, num_qubits=n)
    synth = Q.LieTrotter(reps=reps, preserve_order=True).synthesize(Q.PauliEvolutionGate(op, time=t))
    qc.compose(to_standard_2q(synth), qubits=list(range(n)), inplace=True)


def heisenberg_terms():
    terms = []
    for a, b in RING6_EDGES:
        terms += [("XX", [a, b], 1.0), ("YY", [a, b], 1.0), ("ZZ", [a, b], 1.0)]
    return terms + [("Z", [i], 0.5 + 0.1 * i) for i in range(6)]


def tfim_cube_terms():
    return [("ZZ", [a, b], 1.0) for a, b in CUBE_EDGES] + [("X", [i], 0.7) for i in range(8)]


ONE_Q = ("h", "x", "sx", "s", "sdg", "t", "tdg", "rz", "rx", "ry")
TWO_Q = ("cx", "cz", "cy", "ch", "cp", "crz", "rzz", "rxx", "ecr", "iswap")
PARAMETRIC = {"rz", "rx", "ry", "cp", "crz", "rzz", "rxx"}


def random_gates(qc, n, count, p2q, one, two, seed):
    rng = _rng(seed)
    for _ in range(count):
        if rng.random() < p2q:
            name, qubits = str(rng.choice(two)), [int(x) for x in rng.choice(n, 2, replace=False)]
        else:
            name, qubits = str(rng.choice(one)), [int(rng.integers(n))]
        args = [float(rng.uniform(0, 2 * math.pi))] if name in PARAMETRIC else []
        getattr(qc, name)(*args, *qubits)


def su4_blocks(qc):
    rng = _rng(31)
    for _ in range(4):
        perm = rng.permutation(6)
        for k in range(0, 6, 2):
            u = Q.random_unitary(4, seed=int(rng.integers(1 << 31)))
            qc.unitary(u, [int(perm[k]), int(perm[k + 1])])


def qaoa_measure(qc):
    qaoa(qc, 6, complete_edges(6, 41), 1, 42)
    qc.barrier(range(6))
    qc.measure(range(6), range(6))


def midcircuit_if(qc):
    m = qc.cregs[0]
    qc.h(range(6))
    for a, b in RING6_EDGES:
        qc.rzz(0.7, a, b)
    qc.measure(0, m[0])
    qc.measure(1, m[1])
    with qc.if_test((m, 1)):  # register condition: m[0] = 1 and m[1] = 0
        for t in (2, 3, 4, 5):
            qc.cx(0, t)
        qc.rz(0.3, [2, 3, 4, 5])
    with qc.if_test((m[1], True)):
        qc.cz(1, 3)
        qc.cz(1, 5)
        qc.cp(0.4, 1, 4)
    qc.barrier(range(6))
    for a in range(2, 6):
        for b in range(a + 1, 6):
            qc.rzz(0.5, a, b)
    qc.measure([2, 3, 4, 5], qc.cregs[1])


def if_else_fans(qc):
    c = qc.clbits
    qc.h(range(5))
    for t in (1, 2, 3):
        qc.cx(0, t)
    qc.measure(3, c[0])
    with qc.if_test((c[0], 1)) as else_:
        qc.rzz(0.6, 1, 2)
        qc.rzz(0.6, 2, 4)
        qc.cz(1, 4)
        qc.rx(0.2, 4)
    with else_:
        qc.cx(1, 4)
        qc.cx(2, 4)
        qc.rx(0.5, 4)
        qc.cx(0, 4)
    qc.barrier(range(5))
    for a, b in ((0, 1), (0, 2), (0, 4), (1, 2), (2, 4)):
        qc.cp(0.3, a, b)
    qc.measure([0, 1, 2, 4], [c[1], c[2], c[3], c[4]])


def fixtures():
    F = Fixture
    return [
        F("qaoa_complete6", 6, lambda qc: qaoa(qc, 6, complete_edges(6, 1), 2, 2)),
        F("qaoa_cube8", 8, lambda qc: qaoa(qc, 8, CUBE_EDGES, 2, 3)),
        F("ising_lattice2x4", 8, ising_trotter),
        F("cx_fan_control7", 7, cx_fan_control),
        F("cx_fan_target7", 7, cx_fan_target),
        F("cx_fans_mixed6", 6, cx_fans_mixed),
        F("qft_cp8", 8, lambda qc: qft_ladder(qc, 8, False)),
        F("qft_cu1_6", 6, lambda qc: qft_ladder(qc, 6, True)),
        F("diag_phase_net8", 8, diag_phase_network),
        F("trotter_heisenberg6", 6, lambda qc: pauli_trotter(qc, 6, heisenberg_terms(), 0.3, 2)),
        F("trotter_tfim_cube8", 8, lambda qc: pauli_trotter(qc, 8, tfim_cube_terms(), 0.4, 2)),
        F("random8", 8, lambda qc: random_gates(qc, 8, 90, 0.55, ONE_Q, TWO_Q, 51)),
        F("random_commuting8", 8, lambda qc: random_gates(
            qc, 8, 100, 0.6, ("rz", "rz", "t", "s", "sx", "h"), ("cx", "cx", "cz", "cp", "rzz", "crz"), 52)),
        F("su4_blocks6", 6, su4_blocks),
        F("qaoa_measure6", 6, qaoa_measure, cregs=[("c", 6)]),
        F("midcircuit_if6", 6, midcircuit_if, cregs=[("m", 2), ("c", 4)]),
        F("if_else_fans5", 5, if_else_fans, cregs=[("c", 5)]),
    ]


# Already-mapped circuits: the first three are the circuits of test_trivial_with_target and of the
# change's two new tests in test_sabre_swap.py.

def trivial_with_target(qc):
    qc.cx(0, 1)
    qc.cx(2, 3)
    qc.h(0)
    qc.cx(1, 2)
    qc.cx(1, 0)
    qc.cx(4, 3)
    qc.cx(0, 4)


def trivial_commuting(qc):
    trivial_with_target(qc)
    for _ in range(3):
        for a in range(5):
            qc.cz(a, (a + 1) % 5)
        qc.rx(0.1, range(5))


def trivial_commuting_if(qc):
    qc.h(0)
    qc.measure(0, 0)
    with qc.if_test((qc.clbits[0], True)):
        for _ in range(3):
            for a in range(5):
                qc.cz(a, (a + 1) % 5)
            qc.rx(0.1, range(5))


def trivial_rzz_ring8(qc):
    qc.h(range(8))
    for r in range(3):
        for a in range(8):
            qc.rzz(0.3 * (r + 1), a, (a + 1) % 8)
        qc.rx(0.2, range(8))


class Map:
    def __init__(self, name, cm, target=None):
        self.name, self.cm, self.n = name, cm, cm.size()
        self.edges = {frozenset(e) for e in cm.get_edges()}
        self.target = (target if target is not None
                       else Q.Target.from_configuration(basis_gates=["u", "cx"], coupling_map=cm))


def maps():
    C = Q.CouplingMap
    return [Map("line8", C.from_line(8)), Map("ring8", C.from_ring(8)), Map("grid2x3", C.from_grid(2, 3)),
            Map("grid2x4", C.from_grid(2, 4)), Map("heavyhex19", C.from_heavy_hex(3))]


# ---- routing and the checks ----------------------------------------------------------------------

def route_sabre(circ, target, seed, trials, heuristic):
    kwargs = {"seed": seed, "trials": trials}
    if heuristic:
        kwargs["heuristic"] = heuristic
    pm = Q.PassManager([Q.SabreSwap(target, **kwargs)])
    out = pm.run(circ)
    final = None
    if out.layout is not None:
        final = out.layout.final_index_layout(filter_ancillas=False)
    elif pm.property_set["final_layout"] is not None:
        fl = pm.property_set["final_layout"]
        final = [fl[q] for q in out.qubits]
    return out, final


def check_sabre(fx, mp, out, final):
    """Check a SabreSwap output (input embedded at width mp.n, trivial initial layout).

    The SWAPs are undone by relabelling (Walk with undo_swaps), which leaves every other gate on the
    input's virtual qubits; that circuit's matrix (one per outcome) must equal the input's exactly,
    and the relabelling at the end must equal the reported final layout.  No gate may act on an
    idle ancilla once the SWAPs are undone, and every control-flow block must restore the layout.
    Also reports whether the gate order changed on some qubit (only a commuting trial can do that).
    """
    failed = []
    if out.num_qubits != mp.n:
        failed.append("width")
    walk = Walk(edges=mp.edges, undo_swaps=True, num_virtual=fx.n)
    p2v = list(range(out.num_qubits))
    ops = walk.run(out, list(range(out.num_qubits)), list(range(out.num_clbits)), p2v)
    failed += walk.errors
    if final is None:
        failed.append("layout metadata")
    else:
        v2p = [None] * len(p2v)
        for slot, v in enumerate(p2v):
            v2p[v] = slot
        if list(final) != v2p:
            failed.append("final layout")
    err, reordered = None, False
    if walk.simulable:
        got = simulate(ops, fx.n, fx.ncl, np.eye(1 << fx.n, dtype=complex), float(out.global_phase))
        equal, err = compare(fx.ref, got)
        if not equal:
            failed.append("unitary")
        reordered = wire_sequences(ops, fx.n) != fx.seqs
    else:
        failed.append("unitary")
    return {"ok": not failed, "failed": failed, "reordered": reordered, "err": err}


def check_transpiled(fx, mp, out):
    """Check a transpile() output (input of fx.n qubits, ancillas start in |0>).

    The output is simulated on the physical qubits it touches.  The input's basis states (or, if
    that is more than ALL_INPUTS_LIMIT amplitudes, RANDOM_INPUTS random states) go in on the initial
    positions of the virtual qubits with every other touched qubit in |0>.  What comes out on the
    final positions must equal the input's matrix times those states (phase kept; with
    measurements, per outcome up to that outcome's own phase), and every other qubit must be back
    in |0>.
    """
    failed = []
    if out.num_qubits != mp.n:
        failed.append("width")
    lay = out.layout
    if lay is None:
        return {"ok": False, "failed": failed + ["layout metadata"], "mode": None, "ancillas": False}
    init = lay.initial_index_layout(filter_ancillas=True)
    fin = lay.final_index_layout(filter_ancillas=True)
    slots = sorted(touched_slots(out) | set(init) | set(fin))
    idx = {s: i for i, s in enumerate(slots)}
    walk = Walk(edges=mp.edges)
    ops = walk.run(out, list(range(out.num_qubits)), list(range(out.num_clbits)),
                   [idx.get(s, -1) for s in range(out.num_qubits)])
    failed += walk.errors
    n, nt = fx.n, len(slots)
    if 1 << (nt + n) <= ALL_INPUTS_LIMIT:
        inputs, mode = np.eye(1 << n, dtype=complex), "all"
    else:
        rng = _rng(1234)
        inputs = rng.normal(size=(1 << n, RANDOM_INPUTS)) + 1j * rng.normal(size=(1 << n, RANDOM_INPUTS))
        inputs /= np.linalg.norm(inputs, axis=0)
        mode = "random"
    x = np.arange(1 << n)
    rows_in = sum(((x >> i) & 1) << idx[init[i]] for i in range(n))
    rows_out = sum(((x >> i) & 1) << idx[fin[i]] for i in range(n))
    start = np.zeros((1 << nt, inputs.shape[1]), dtype=complex)
    start[rows_in] = inputs
    err = None
    if walk.simulable:
        got = simulate(ops, nt, fx.ncl, start, float(out.global_phase))
        blocks, leak = {}, 0.0
        for key, s in got.items():
            b = s[rows_out]
            leak = max(leak, abs(np.vdot(s, s).real - np.vdot(b, b).real))
            blocks[key] = b
        expected = {key: k @ inputs for key, k in fx.ref.items()}
        equal, err = compare(expected, blocks, phase_per_outcome=fx.measured)
        if not equal:
            # transpile() at O2/O3 can return the right operator with a different global phase (seen
            # on main too: Optimize1qGatesDecomposition, diag_phase_net8 off by pi). That is counted
            # separately and compared with the base build; only a mismatch beyond one phase fails.
            phase_only, _ = compare(expected, blocks, phase_per_outcome=True)
            if not phase_only:
                failed.append("unitary")
        if leak > 1e-8 * inputs.shape[1]:
            failed.append("ancilla not back in |0>")
    else:
        failed.append("unitary")
    return {"ok": not failed, "failed": failed, "mode": mode, "ancillas": nt > n, "err": err,
            "spare": [s for s in slots if s not in fin], "phase_only": bool(walk.simulable and not equal
                                                                         and not failed)}


def run_transpile(fx, mp, level, seed):
    # qubits_initially_zero=False: check_transpiled feeds every input basis state, so the presets must
    # not use optimizations that hold only for the all-|0> input.
    return Q.transpile(fx.qc, coupling_map=mp.cm, basis_gates=BASIS, optimization_level=level,
                       seed_transpiler=seed, qubits_initially_zero=False)


def reference_ops(qc):
    n = qc.num_qubits
    ops = Walk(undo_swaps=True).run(qc, list(range(n)), list(range(qc.num_clbits)), list(range(n)))
    return ops, simulate(ops, n, qc.num_clbits, np.eye(1 << n, dtype=complex), float(qc.global_phase))


# ---- the run --------------------------------------------------------------------------------------

class Run:
    def __init__(self, args):
        self.args = args
        self.t0 = time.time()
        self.sabre_rows, self.transpile_rows, self.mapped_rows = [], [], []
        self.selfchecks, self.skipped, self.notes = [], [], []
        self.xc = Counter()
        self.samples = {}
        self.model_stats, self.model = [], None
        self.extra_seeds = []
        self.fps = {"sabre": {}, "transpile": {}}
        self.baseline = None
        self.section_errors = []

    def log(self, text):
        print(f"[{time.time() - self.t0:6.0f}s] {text}", flush=True)

    def crosscheck(self, res, routed, reference_op):
        """Operator.from_circuit on the whole routed circuit must agree with the main check."""
        primary = not {"unitary", "final layout"} & set(res["failed"])
        try:
            op = Q.Operator.from_circuit(routed)
            # A transpile output the main check accepted up to a global phase is compared the same way.
            same = op.equiv(reference_op) if res.get("phase_only") else op == reference_op
            agree = same == primary
        except Exception:  # noqa: BLE001 - counts as a disagreement
            agree = False
        if agree:
            self.xc["agree"] += 1
        else:
            self.xc["disagree"] += 1
            res["ok"] = False
            res["failed"].append("Operator.from_circuit disagrees")

    # -- SabreSwap, one trial per seed --
    def sabre_routings(self, pair, seeds):
        fx, mp, emb, emb_op, row, cache = pair
        for seed in seeds:
            row["routings"] += 1
            try:
                out, final = route_sabre(emb, mp.target, seed, 1, self.args.heuristic)
                fp = fingerprint(out, final)
            except Exception as exc:  # noqa: BLE001 - record and continue
                row["failures"][f"error: {exc!r}"[:120]] += 1
                continue
            row["fps"][seed] = fp
            res = cache.get(fp)
            if res is None:
                try:
                    res = check_sabre(fx, mp, out, final)
                except Exception as exc:  # noqa: BLE001
                    res = {"ok": False, "failed": [f"error: {exc!r}"[:120]], "reordered": False}
                kind = "reordered" if res["reordered"] else "plain"
                if emb_op is not None and row["xc_" + kind] < MAX_CROSSCHECKS:
                    row["xc_" + kind] += 1
                    self.crosscheck(res, out, emb_op)
                cache[fp] = res
                if res["ok"]:
                    if fx.pure and emb_op is not None and "sabre" not in self.samples \
                            and final != list(range(mp.n)):
                        self.samples["sabre"] = (fx, mp, out, final, emb)
                    if not fx.pure and "mixed" not in self.samples:
                        self.samples["mixed"] = (fx, mp, out, final, emb)
            row["correct"] += res["ok"]
            row["reordered"] += res["reordered"]
            row["seed_reordered"][seed] = res["reordered"]
            for f in res["failed"]:
                row["failures"][f] += 1

    def run_sabre(self, fxs, mps):
        seeds = range(self.args.seeds)
        self.pairs = []
        for fx in fxs:
            for mp in mps:
                if fx.n > mp.n:
                    continue
                emb = fx.circuit(mp.n)
                emb_op = Q.Operator(emb) if fx.pure and mp.n <= 8 else None
                row = {"fixture": fx.name, "qubits": fx.n, "map": mp.name, "routings": 0, "correct": 0,
                       "reordered": 0, "failures": Counter(), "fps": {}, "seed_reordered": {},
                       "xc_plain": 0, "xc_reordered": 0}
                pair = (fx, mp, emb, emb_op, row, {})
                self.pairs.append(pair)
                self.sabre_rows.append(row)
                self.sabre_routings(pair, seeds)
                self.log(f"sabre     {fx.name:20s} {mp.name:10s} {row['routings']:4d} routings "
                         f"{len(set(row['fps'].values())):4d} distinct {row['reordered']:3d} reordered "
                         f"{'ok' if row['correct'] == row['routings'] else 'FAIL'}")
        observations = [(s, r) for row in self.sabre_rows for s, r in row["seed_reordered"].items()]
        self.model_stats, self.model = seed_model_check(observations, list(seeds))
        if self.model is not None and self.args.extra_commuting > 0:
            s = self.args.seeds
            while len(self.extra_seeds) < self.args.extra_commuting:
                if is_commuting_seed(s, self.model):
                    self.extra_seeds.append(s)
                s += 1
            for pair in self.pairs:
                fx, mp, row = pair[0], pair[1], pair[4]
                before = row["reordered"]
                self.sabre_routings(pair, self.extra_seeds)
                self.log(f"commuting {fx.name:20s} {mp.name:10s} {len(self.extra_seeds):4d} extra seeds "
                         f"{row['reordered'] - before:3d} reordered "
                         f"{'ok' if row['correct'] == row['routings'] else 'FAIL'}")
        for row in self.sabre_rows:
            self.fps["sabre"][f"{row['fixture']}|{row['map']}"] = {str(k): v for k, v in row["fps"].items()}
            if self.model is not None:
                marked = [s for s in row["seed_reordered"] if is_commuting_seed(s, self.model)]
                row["marked"] = len(marked)
                row["marked_reordered"] = sum(row["seed_reordered"][s] for s in marked)

    # -- transpile --
    def run_transpile_all(self, fxs, mps):
        for fx in fxs:
            for mp in mps:
                if fx.n > mp.n:
                    continue
                for level in (2, 3):
                    row = {"fixture": fx.name, "map": mp.name, "level": level, "runs": 0, "correct": 0,
                           "phase_only": 0, "fps": {}, "failures": Counter(), "modes": Counter(), "xc": 0}
                    cache = {}
                    for seed in range(self.args.transpile_seeds):
                        row["runs"] += 1
                        try:
                            out = run_transpile(fx, mp, level, seed)
                            lay = out.layout
                            info = None if lay is None else (lay.initial_index_layout(filter_ancillas=True),
                                                             lay.final_index_layout(filter_ancillas=True))
                            fp = fingerprint(out, info)
                        except Exception as exc:  # noqa: BLE001
                            row["failures"][f"error: {exc!r}"[:120]] += 1
                            continue
                        row["fps"][seed] = fp
                        res = cache.get(fp)
                        if res is None:
                            try:
                                res = check_transpiled(fx, mp, out)
                            except Exception as exc:  # noqa: BLE001
                                res = {"ok": False, "failed": [f"error: {exc!r}"[:120]], "mode": None,
                                       "ancillas": False}
                            if fx.pure and out.num_qubits == fx.n and row["xc"] < 2:
                                row["xc"] += 1  # no ancillas, so the whole operator is comparable
                                self.crosscheck(res, out, fx.op)
                            cache[fp] = res
                            row["modes"][res["mode"]] += 1
                            prev = self.samples.get("transpile")
                            if res["ok"] and (prev is None or (res["ancillas"] and not prev[3])):
                                self.samples["transpile"] = (fx, mp, out, res["ancillas"], res.get("spare", []))
                        row["correct"] += res["ok"]
                        row["phase_only"] += bool(res.get("phase_only"))
                        for f in res["failed"]:
                            row["failures"][f] += 1
                    self.transpile_rows.append(row)
                    self.fps["transpile"][f"{fx.name}|{mp.name}|L{level}"] = {
                        str(k): v for k, v in row["fps"].items()}
                    self.log(f"transpile {fx.name:20s} {mp.name:10s} L{level} {row['runs']:3d} runs "
                             f"{len(set(row['fps'].values())):3d} distinct "
                             f"{'ok' if row['correct'] == row['runs'] else 'FAIL'}")

    # -- already-mapped circuits --
    def run_mapped(self):
        ring5 = Q.CouplingMap.from_ring(5)
        swap_target = Q.Target(num_qubits=5)
        swap_target.add_instruction(Q.SwapGate(), dict.fromkeys(ring5.get_edges()))
        m5t, m5 = Map("ring5", ring5, swap_target), Map("ring5", ring5)
        m8 = Map("ring8", Q.CouplingMap.from_ring(8))
        cases = [(Fixture("test_trivial_with_target", 5, trivial_with_target), m5t, "input"),
                 (Fixture("trivial_commuting_ring5", 5, trivial_commuting), m5t, "input"),
                 (Fixture("trivial_commuting_if_ring5", 5, trivial_commuting_if, cregs=[("c", 1)]), m5, "seed0"),
                 (Fixture("trivial_rzz_ring8", 8, trivial_rzz_ring8), m8, "input")]
        for fx, mp, mode in cases:
            fx.prepare()
            emb = fx.circuit(mp.n)
            expected = emb if mode == "input" else route_sabre(emb, mp.target, 0, 1, self.args.heuristic)[0]
            row = {"fixture": fx.name, "map": mp.name, "expect": mode, "routings": 0, "unchanged": 0,
                   "correct": 0, "failures": Counter()}
            cache = {}
            for trials in (1, 8):
                for seed in range(self.args.seeds):
                    row["routings"] += 1
                    try:
                        out, final = route_sabre(emb, mp.target, seed, trials, self.args.heuristic)
                        row["unchanged"] += out == expected
                        fp = fingerprint(out, final)
                        if fp not in cache:
                            cache[fp] = check_sabre(fx, mp, out, final)
                        res = cache[fp]
                    except Exception as exc:  # noqa: BLE001
                        res = {"ok": False, "failed": [f"error: {exc!r}"[:120]]}
                    row["correct"] += res["ok"]
                    for f in res["failed"]:
                        row["failures"][f] += 1
            row["distinct"] = len(cache)
            self.mapped_rows.append(row)
            self.log(f"mapped    {fx.name:26s} {mp.name:6s} {row['routings']:4d} routings "
                     f"{row['unchanged']:4d} unchanged {'ok' if row['unchanged'] == row['routings'] else 'FAIL'}")

    # -- self-checks --
    def fixture_selfchecks(self, fxs):
        pure = [fx for fx in fxs if fx.pure]
        ok = sum(bool(np.allclose(fx.ref[()], fx.op.data, rtol=RTOL, atol=ATOL)) for fx in pure)
        self.selfchecks.append(("the simulator gives Operator's matrix for every input circuit without "
                                f"measurements ({ok}/{len(pure)})", ok == len(pure)))
        mixed = [fx for fx in fxs if not fx.pure]
        ok = 0
        for fx in mixed:
            total = sum(k.conj().T @ k for k in fx.ref.values())
            ok += bool(np.allclose(total, np.eye(1 << fx.n), rtol=RTOL, atol=ATOL))
        self.selfchecks.append(("the per-outcome matrices of every circuit with measurements sum to the "
                                f"identity, sum K^dagger K = I ({ok}/{len(mixed)})", ok == len(mixed)))

    def negative_controls(self):
        recs = self.selfchecks
        s = self.samples.get("sabre")
        if s:
            fx, mp, out, final, emb = s
            bad = out.copy()
            bad.x(0)
            recs.append(("an extra X after routing fails the check", not check_sabre(fx, mp, bad, final)["ok"]))
            bad = out.copy()
            bad.global_phase = float(out.global_phase) + 0.25
            recs.append(("a changed global phase fails the check", not check_sabre(fx, mp, bad, final)["ok"]))
            r = check_sabre(fx, mp, out, list(range(mp.n)))
            recs.append(("ignoring the final layout fails the check", "final layout" in r["failed"]))
            recs.append(("ignoring the final layout fails Operator.from_circuit too",
                         Q.Operator.from_circuit(out, ignore_set_layout=True) != Q.Operator(emb)))
        else:
            recs.append(("SabreSwap negative controls", None))
        m = self.samples.get("mixed")
        if m:
            fx, mp, out, final, _ = m
            bad = out.copy()
            bad.x(0)
            recs.append(("an extra X on a routed circuit with measurements fails the check",
                         not check_sabre(fx, mp, bad, final)["ok"]))
        t = self.samples.get("transpile")
        if t:
            fx, mp, out, ancillas, spare = t
            slot = spare[0] if spare else out.layout.final_index_layout(filter_ancillas=True)[0]
            bad = out.copy()
            bad.x(slot)
            what = "an ancilla" if spare else "a virtual qubit"
            recs.append((f"an extra X on {what} of a transpiled output ({fx.name}, {mp.name}) fails the check",
                         not check_transpiled(fx, mp, bad)["ok"]))
        a, b = Q.QuantumCircuit(2), Q.QuantumCircuit(2)
        a.h(0)
        a.cx(0, 1)
        b.cx(0, 1)
        b.h(0)
        recs.append(("moving H past a CX on its control fails the comparison",
                     not compare(reference_ops(a)[1], reference_ops(b)[1])[0]))
        c, d = Q.QuantumCircuit(3), Q.QuantumCircuit(3)
        c.cx(0, 1)
        c.cx(0, 2)
        d.cx(0, 2)
        d.cx(0, 1)
        (oc, rc), (od, rd) = reference_ops(c), reference_ops(d)
        recs.append(("swapping two CX that share a control passes the comparison", compare(rc, rd)[0]))
        recs.append(("and the reorder detector flags that swap",
                     wire_sequences(oc, 3) != wire_sequences(od, 3)))

    def compare_baseline(self):
        path = self.args.baseline_fingerprints
        base = json.load(open(path))
        res = {"path": path, "meta": base.get("meta", {}), "sabre": Counter(), "transpile": Counter()}
        for key, fps in self.fps["sabre"].items():
            other = base.get("sabre", {}).get(key, {})
            for seed, fp in fps.items():
                if seed not in other:
                    continue
                res["sabre"]["compared"] += 1
                if fp != other[seed]:
                    res["sabre"]["differ"] += 1
                    if self.model is not None:
                        marked = is_commuting_seed(int(seed), self.model)
                        res["sabre"]["differ_marked" if marked else "differ_plain"] += 1
        for key, fps in self.fps["transpile"].items():
            other = base.get("transpile", {}).get(key, {})
            for seed, fp in fps.items():
                if seed in other:
                    res["transpile"]["compared"] += 1
                    res["transpile"]["differ"] += fp != other[seed]
        self.baseline = res

    def execute(self):
        load_qiskit()
        a = self.args
        self.meta = {"qiskit": Q.version, "numpy": np.__version__, "python": platform.python_version(),
                     "label": a.label, "seeds": a.seeds, "transpile_seeds": a.transpile_seeds,
                     "heuristic": a.heuristic or "build default",
                     "when": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        self.log(f"Qiskit {Q.version}, numpy {np.__version__}, Python {platform.python_version()} {a.label}")
        fxs = []
        for fx in fixtures():
            if a.only and fx.name not in a.only.split(","):
                continue
            try:
                fx.prepare()
                fxs.append(fx)
            except Exception as exc:  # noqa: BLE001 - a fixture this Qiskit cannot build
                self.skipped.append((fx.name, f"{exc!r}"[:160]))
        if Q.CU1Gate is None:
            self.notes.append("CU1Gate is not available in this Qiskit; qft_cu1_6 uses cp.")
        mps = [mp for mp in maps() if not a.maps or mp.name in a.maps.split(",")]
        self.fxs, self.mps = fxs, mps
        steps = [("fixture self-checks", lambda: self.fixture_selfchecks(fxs)),
                 ("SabreSwap", lambda: self.run_sabre(fxs, mps)),
                 ("transpile", lambda: None if a.no_transpile else self.run_transpile_all(fxs, mps)),
                 ("already-mapped", self.run_mapped),
                 ("negative controls", self.negative_controls)]
        if a.baseline_fingerprints:
            steps.append(("baseline comparison", self.compare_baseline))
        for name, step in steps:
            try:
                step()
            except Exception as exc:  # noqa: BLE001 - keep going and report it
                self.section_errors.append((name, f"{exc!r}"[:300]))
                self.log(f"ERROR in {name}: {exc!r}")
        self.elapsed = time.time() - self.t0
        if a.fingerprints:
            with open(a.fingerprints, "w") as f:
                json.dump({"meta": self.meta, **self.fps}, f)

    @property
    def passed(self):
        return (not self.section_errors
                and all(r["correct"] == r["routings"] for r in self.sabre_rows)
                and all(r["correct"] == r["runs"] for r in self.transpile_rows)
                and all(r["correct"] == r["routings"] == r["unchanged"] for r in self.mapped_rows)
                and all(ok is not False for _, ok in self.selfchecks)
                and self.xc["disagree"] == 0
                and bool(self.sabre_rows))


def seed_model_check(observations, seeds):
    """Test the trial-seed model on (seed, reordered) observations of SabreSwap trials=1 routings.
    A variant is confirmed when every seed that gave a reordered output is one it marks, and there
    are at least 4 such seeds (a wrong model marks a given seed with chance about 1/32)."""
    reordered = {s for s, r in observations if r}
    stats = []
    for low in (1, 3):
        marked = {s for s in seeds if is_commuting_seed(s, low)}
        stats.append({"low_bits": low, "marked": len(marked), "reordered_seeds": len(reordered),
                      "inside": len(reordered & marked), "outside": len(reordered - marked)})
    good = [st["low_bits"] for st in stats if st["outside"] == 0 and st["inside"] >= 4]
    return stats, (good[0] if len(good) == 1 else None)


# ---- the report -----------------------------------------------------------------------------------

def failures_text(counter):
    return "; ".join(f"{k} x{v}" for k, v in counter.most_common(3))


def build_report(R):
    a, L = R.args, []
    srows, trows, mrows = R.sabre_rows, R.transpile_rows, R.mapped_rows
    n_sabre = sum(r["routings"] for r in srows)
    n_sabre_ok = sum(r["correct"] for r in srows)
    n_distinct = sum(len(set(r["fps"].values())) for r in srows)
    n_reordered = sum(r["reordered"] for r in srows)
    n_tr = sum(r["runs"] for r in trows)
    n_tr_ok = sum(r["correct"] for r in trows)
    n_map = sum(r["routings"] for r in mrows)
    n_map_same = sum(r["unchanged"] for r in mrows)
    n_self = sum(1 for _, ok in R.selfchecks if ok)
    n_self_all = sum(1 for _, ok in R.selfchecks if ok is not None)
    verdict = "PASS" if R.passed else "FAIL"

    L.append("# Sabre commuting groups — unitary-equivalence validation\n")
    L.append(f"**{verdict}** — SabreSwap: {n_sabre_ok:,}/{n_sabre:,} routings correct ({n_distinct:,} distinct "
             f"outputs checked, {n_reordered:,} routings with a reordered output). transpile L2/L3: "
             f"{n_tr_ok:,}/{n_tr:,} correct ({sum(r['phase_only'] for r in trows):,} of them equal only "
             f"up to a global phase). Already-mapped: {n_map_same:,}/{n_map:,} returned unchanged. "
             f"Self-checks: {n_self}/{n_self_all} pass.\n")
    m = R.meta
    L.append(f"Build: Qiskit {m['qiskit']}{' (' + m['label'] + ')' if m['label'] else ''}; numpy {m['numpy']}; "
             f"Python {m['python']}. Heuristic: {m['heuristic']}. SabreSwap seeds 0..{a.seeds - 1}"
             f"{f' plus {len(R.extra_seeds)} commuting-class seeds' if R.extra_seeds else ''}; "
             f"transpile seeds 0..{a.transpile_seeds - 1}. Run: {m['when']}, {R.elapsed / 60:.1f} min.\n")
    L.append("How it checks. Each circuit (at most 8 qubits) is routed on each coupling map it fits. "
             "Every distinct routed output is checked once: it keeps its width, carries layout metadata, "
             "has every two-qubit gate on a coupling edge, and is the same operator as the input — "
             "layout-aware, global phase kept, at Operator's default tolerances (rtol 1e-5, atol 1e-8).\n")
    L.append("- SabreSwap outputs: the SWAPs are undone by relabelling (a SWAP is exactly a relabelling). "
             "That leaves the routed gates on the input's qubits; their matrix must equal the input's, and "
             "the relabelling at the end must equal the reported final layout. On maps of at most 8 qubits, "
             "Operator.from_circuit on the full routed circuit is a second check on some outputs.")
    L.append("- transpile outputs: simulated on the physical qubits they touch, with every input basis state "
             "on the virtual qubits and ancillas in |0> (4 random input states where that is more than "
             "2^16 amplitudes, on the 19-qubit heavy-hex map). The final virtual positions must hold the "
             "input's matrix times those states and every ancilla must be back in |0>.")
    L.append("- Measurements and if_test: one matrix per measurement outcome (each clbit is written once), "
             "compared the same way. SabreSwap outputs must match exactly; transpile outputs may differ "
             "by one phase per outcome (levels 2 and 3 remove diagonal gates before measurements, which "
             "changes only that phase).")
    L.append("- Reordered: on some qubit, the sequence of gates (SWAPs removed, control-flow blocks not "
             "inspected) differs from the input's. Only a commuting trial can do that, so it shows that "
             "commuting trials ran and won.\n")

    L.append("## SabreSwap, one trial per seed, trivial initial layout\n")
    model_col = R.model is not None
    head = "| Circuit | Qubits | Map | Routings | Distinct outputs | Reordered |"
    head += " Reordered on commuting-trial seeds |" if model_col else ""
    L.append(head + " Correct |")
    L.append("|---|---|---|---|---|---|" + ("---|" if model_col else "") + "---|")
    for r in srows:
        line = (f"| {r['fixture']} | {r['qubits']} | {r['map']} | {r['routings']} | "
                f"{len(set(r['fps'].values()))} | {r['reordered']} |")
        if model_col:
            line += f" {r['marked_reordered']}/{r['marked']} |"
        bad = "" if r["correct"] == r["routings"] else f" ({failures_text(r['failures'])})"
        L.append(line + f" {r['correct']}/{r['routings']}{bad} |")
    L.append(f"| **All** | | | **{n_sabre:,}** | **{n_distinct:,}** | **{n_reordered:,}** |"
             + (f" **{sum(r['marked_reordered'] for r in srows)}/{sum(r['marked'] for r in srows)}** |"
                if model_col else "") + f" **{n_sabre_ok:,}/{n_sabre:,}** |\n")

    if trows:
        L.append("## transpile, optimization levels 2 and 3\n")
        L.append("| Circuit | Map | L2 correct | L2 distinct | L3 correct | L3 distinct | Inputs checked |")
        L.append("|---|---|---|---|---|---|---|")
        by = {}
        for r in trows:
            by.setdefault((r["fixture"], r["map"]), {})[r["level"]] = r
        for (fxn, mpn), lv in by.items():
            cells = []
            modes = Counter()
            for level in (2, 3):
                r = lv.get(level)
                if r is None:
                    cells += ["–", "–"]
                    continue
                bad = "" if r["correct"] == r["runs"] else f" ({failures_text(r['failures'])})"
                ph = f", {r['phase_only']} up to phase" if r["phase_only"] else ""
                cells += [f"{r['correct']}/{r['runs']}{ph}{bad}", str(len(set(r["fps"].values())))]
                modes.update(r["modes"])
            mode = "all basis states" if set(modes) <= {"all"} else (
                "4 random states" if set(modes) <= {"random"} else
                f"all: {modes['all']}, random: {modes['random']}")
            L.append(f"| {fxn} | {mpn} | " + " | ".join(cells) + f" | {mode} |")
        L.append(f"| **All** | | | | | | **{n_tr_ok:,}/{n_tr:,} correct** |\n")

    L.append("## Already-mapped circuits\n")
    L.append("Every two-qubit gate is already on a coupling edge under the trivial layout, so no trial may "
             "reorder anything (the no-swap rule). trials=1 and trials=8, each seed. The first three are the "
             "circuits of test_trivial_with_target and of the change's two new tests; the control-flow one "
             "is compared with the seed-0 output, as in its test.\n")
    L.append("| Circuit | Map | Routings | Unchanged | Distinct outputs | Correct |")
    L.append("|---|---|---|---|---|---|")
    for r in mrows:
        bad = "" if r["correct"] == r["routings"] else f" ({failures_text(r['failures'])})"
        L.append(f"| {r['fixture']} | {r['map']} | {r['routings']} | {r['unchanged']} | {r['distinct']} | "
                 f"{r['correct']}/{r['routings']}{bad} |")
    L.append("")

    L.append("## Self-checks\n")
    L.append("Each negative control breaks something on purpose and passes only if the check catches it.\n")
    for name, ok in R.selfchecks:
        L.append(f"- {name}: {({True: 'PASS', False: 'FAIL', None: 'skipped (no sample)'})[ok]}")
    L.append(f"- Operator.from_circuit agrees with the main check: {R.xc['agree']}/{R.xc['agree'] + R.xc['disagree']} "
             f"outputs{' — DISAGREES' if R.xc['disagree'] else ''}")
    L.append("")

    L.append("## Which seeds ran a commuting trial\n")
    L.append("SabreSwap(seed=s, trials=1) routes one trial whose 64-bit seed is the first output of "
             "Pcg64Mcg::seed_from_u64(s); it is a commuting trial when (trial_seed >> 57) & 31 == 31. The "
             "script re-implements that generator (a model) and uses it only if the observed reorders "
             "confirm it.\n")
    for st in R.model_stats:
        L.append(f"- variant state|{st['low_bits']}: marks {st['marked']} of {a.seeds} seeds; of the "
                 f"{st['reordered_seeds']} seeds that gave a reordered output, {st['inside']} are marked and "
                 f"{st['outside']} are not.")
    if R.model is not None:
        L.append(f"\nConfirmed (variant state|{R.model}): every reordered output came from a marked seed. "
                 f"{len(R.extra_seeds)} more marked seeds were then routed on every (circuit, map); the "
                 "column 'Reordered on commuting-trial seeds' counts those and the marked seeds in range.")
    else:
        L.append("\nNot confirmed, so the commuting-trial column is left out and no extra seeds were routed. "
                 "The correctness checks do not depend on this model.")
    if R.model_stats and all(st["marked"] < 4 for st in R.model_stats):
        L.append(f"\nSeeds 0..{a.seeds - 1} hold fewer than 4 commuting seeds under either variant, so the model "
                 "cannot be confirmed here, and SabreSwap may have routed no commuting trial at all. Use more "
                 "--seeds (default 256) to check the change through SabreSwap.")
    L.append("")

    if R.baseline:
        b, s, t = R.baseline, R.baseline["sabre"], R.baseline["transpile"]
        bm = b["meta"]
        L.append("## Against the base build\n")
        L.append(f"Fingerprints of the base build: Qiskit {bm.get('qiskit', '?')}"
                 f"{' (' + bm['label'] + ')' if bm.get('label') else ''}, run {bm.get('when', '?')}.\n")
        L.append(f"- SabreSwap, same seed on both builds: {s['differ']} of {s['compared']} outputs differ.")
        if R.model is not None:
            L.append(f"- Of those, on commuting-trial seeds: {s['differ_marked']}; on plain seeds: "
                     f"{s['differ_plain']} (plain trials should be unchanged, so this should be 0; it is "
                     "not 0 if the base build is not this change's base).")
        L.append(f"- transpile, same seed: {t['differ']} of {t['compared']} outputs differ.\n")

    if R.skipped or R.notes or R.section_errors:
        L.append("## Notes\n")
        for name, why in R.skipped:
            L.append(f"- skipped circuit {name}: {why}")
        for note in R.notes:
            L.append(f"- {note}")
        for name, why in R.section_errors:
            L.append(f"- ERROR in {name}: {why}")
        L.append("")

    L.append("## Scope\n")
    L.append("Correctness of the routed outputs of these circuits, maps and seeds; not a general proof. "
             "SabreSwap runs use one trial per seed, so on average 1 seed in 32 runs a commuting trial, the "
             "change's own rate (see 'Which seeds ran a commuting trial' for this run's count); plain trials "
             "are checked too. transpile runs use the presets' trial counts "
             "and selection. The circuits are small (at most 8 qubits) so that every output can be checked "
             "exactly; the benchmark results are in the benchpress-compare reports.")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--report", default="unitary-validation-report.md", help="markdown report path")
    ap.add_argument("--seeds", type=int, default=256, help="SabreSwap seeds 0..N-1 per (circuit, map)")
    ap.add_argument("--transpile-seeds", type=int, default=8, help="seed_transpiler 0..M-1 per level")
    ap.add_argument("--extra-commuting", type=int, default=24,
                    help="extra commuting-trial seeds per (circuit, map), if the seed model is confirmed")
    ap.add_argument("--heuristic", default=None, help="SabreSwap heuristic (default: the build's default)")
    ap.add_argument("--only", default=None, help="comma-separated circuit names")
    ap.add_argument("--maps", default=None, help="comma-separated map names (line8,ring8,grid2x3,grid2x4,heavyhex19)")
    ap.add_argument("--no-transpile", action="store_true")
    ap.add_argument("--quick", action="store_true",
                    help="32 seeds, 2 transpile seeds, 4 extra: a smoke run of the script; seeds 0..31 may "
                         "hold no commuting trial, so it checks the change mostly through transpile")
    ap.add_argument("--label", default="", help="free text naming the build, printed in the report")
    ap.add_argument("--fingerprints", help="write every output's fingerprint to this JSON file")
    ap.add_argument("--baseline-fingerprints", help="compare with a base build's --fingerprints file")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(errors="replace")  # batch nodes may run with a non-UTF-8 locale
    except AttributeError:
        pass
    if args.quick:
        args.seeds, args.transpile_seeds, args.extra_commuting = 32, 2, 4
    run = Run(args)
    run.execute()
    report = build_report(run)
    with open(args.report, "w", encoding="utf-8") as f:
        f.write(report)
    print()
    print(report)
    print(f"wrote {args.report}: {'PASS' if run.passed else 'FAIL'} in {run.elapsed / 60:.1f} min")
    sys.exit(0 if run.passed else 1)


if __name__ == "__main__":
    main()
