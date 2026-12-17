# This code is part of Qiskit.
#
# (C) Copyright IBM 2026.
#
# This code is licensed under the Apache License, Version 2.0. You may
# obtain a copy of this license in the LICENSE.txt file in the root directory
# of this source tree or at https://www.apache.org/licenses/LICENSE-2.0.
#
# Any modifications or derivative works of this code must retain this
# copyright notice, and modified files need to carry a notice indicating
# that they have been altered from the originals.

"""Tests for explicit use of OptimizePauliLadders before decomposition."""

import numpy as np
from qiskit.circuit import Parameter
from qiskit.circuit.library import PauliEvolutionGate
from qiskit.quantum_info import Operator, SparsePauliOp
from qiskit.synthesis import LieTrotter

from qiskit import QuantumCircuit
from qiskit.transpiler import PassManager, generate_preset_pass_manager
from qiskit.transpiler.passes import OptimizePauliLadders
from test import QiskitTestCase


def _ladder():
    circuit = QuantumCircuit(6, global_phase=0.1)
    for i in range(8):
        a, b = [(0, 1), (1, 2), (0, 2), (3, 1)][i % 4]
        circuit.cx(a, 4)
        circuit.cx(b, 4)
        circuit.rz(0.0123 * (i + 1), 4)
        circuit.cx(b, 4)
        circuit.cx(a, 4)
    return circuit


class TestOptimizePauliLadders(QiskitTestCase):
    """Check operator equality including global phase and preset integration."""

    def assertSameOperator(self, actual, original):
        """Compare to the product formula specified on the input."""
        expected = original.decompose(gates_to_decompose=["PauliEvolution"])
        np.testing.assert_allclose(
            Operator(actual).data, Operator(expected).data, rtol=0, atol=1e-11
        )

    def test_opt_in(self):
        """Preset managers run the pass only when explicitly requested."""
        circuit = _ladder()
        for level in range(4):
            with self.subTest(level=level):
                options = {
                    "optimization_level": level,
                    "basis_gates": ["cx", "rz", "sx", "x"],
                    "seed_transpiler": 111,
                }
                seen = []

                def observe(seen=seen, **kwargs):
                    if isinstance(kwargs["pass_"], OptimizePauliLadders):
                        seen.append(kwargs["dag"].count_ops().get("cx", 0))

                pm = generate_preset_pass_manager(**options)
                pm.run(circuit, callback=observe)
                self.assertEqual(seen, [])
                pm = generate_preset_pass_manager(**options)
                if pm.pre_init is None:
                    pm.pre_init = PassManager()
                pm.pre_init.append(OptimizePauliLadders())
                out = pm.run(circuit, callback=observe)
                self.assertEqual(len(seen), 1)
                self.assertLessEqual(seen[0], 16)
                self.assertSameOperator(out, circuit)

    def test_unrelated_rotations(self):
        """Single-qubit gates on a spectator cannot suppress a useful ladder."""
        reference = OptimizePauliLadders()(_ladder())
        self.assertLessEqual(reference.count_ops()["cx"], 16)
        for count in (7, 8, 9, 48):
            with self.subTest(count=count):
                circuit = _ladder()
                for j in range(count):
                    circuit.rz(0.2 * (j + 1), 5)
                    circuit.h(5)
                out = OptimizePauliLadders()(circuit)
                self.assertEqual(out.count_ops()["cx"], reference.count_ops()["cx"])
                self.assertSameOperator(out, circuit)

    def test_barriers_and_measurement(self):
        """Only substitute within supported spans."""
        circuit = _ladder()
        circuit.barrier()
        circuit.ry(0.27, 3)
        circuit.compose(_ladder(), inplace=True)
        circuit.measure_all()
        out = OptimizePauliLadders()(circuit)
        self.assertLessEqual(out.count_ops()["cx"], 32)
        self.assertEqual(out.count_ops()["barrier"], 2)
        self.assertEqual(out.count_ops()["measure"], 6)
        self.assertSameOperator(
            out.remove_final_measurements(inplace=False),
            circuit.remove_final_measurements(inplace=False),
        )

    def test_decline_unprofitable(self):
        """Keep the original gates if a shorter implementation is unavailable."""
        circuit = QuantumCircuit(4)
        circuit.cx(0, 1)
        circuit.cx(1, 2)
        circuit.rz(0.34, 2)
        circuit.cx(2, 3)
        circuit.rz(0.109, 3)
        circuit.cx(1, 3)
        self.assertEqual(OptimizePauliLadders()(circuit), circuit)

    def test_parameters_and_open_controls(self):
        """Symbolic gates and nonstandard controls are boundaries."""
        circuit = _ladder()
        circuit.rz(Parameter("angle"), 2)
        circuit.cx(1, 4, ctrl_state=0)
        circuit.compose(_ladder(), inplace=True)
        out = OptimizePauliLadders()(circuit)
        self.assertEqual(out.num_parameters, 1)
        self.assertSameOperator(out.assign_parameters([0.2]), circuit.assign_parameters([0.2]))

    def test_mixed(self):
        """Handle both representations with a nontrivial qubit permutation."""
        circuit = _ladder()
        circuit.barrier()
        op = SparsePauliOp(["XXXX", "XXYY", "IIII"], coeffs=[0.125, 0.125, 0.17])
        circuit.append(PauliEvolutionGate(op), [1, 3, 2, 0])
        out = OptimizePauliLadders()(circuit)
        self.assertNotIn("PauliEvolution", out.count_ops())
        self.assertLessEqual(out.count_ops()["cx"], 24)
        self.assertSameOperator(out, circuit)

    def test_products(self):
        """Preserve signs, identity phases and noncommuting group order."""
        rng = np.random.default_rng(782)
        for terms in [
            ["XXXX", "XXYY", "ZIII", "YXYX", "YYXX", "IIII"],
            ["ZZZZ", "ZZZI", "ZZIZ", "IZZZ"] * 140,
        ]:
            op = SparsePauliOp(terms, coeffs=rng.uniform(-0.8, 0.8, len(terms)))
            circuit = QuantumCircuit(4, global_phase=0.235)
            circuit.append(PauliEvolutionGate(op, time=-0.07), range(4))
            out = OptimizePauliLadders()(circuit)
            self.assertNotIn("PauliEvolution", out.count_ops())
            self.assertSameOperator(out, circuit)

    def test_decline_unsupported(self):
        """Do not change alternate synthesis requests or symbolic evolution times."""
        op = SparsePauliOp(["XXXX", "XXYY"])
        for formula, t in [
            (LieTrotter(reps=2), 1.0),
            (LieTrotter(insert_barriers=True), 1.0),
            (LieTrotter(cx_structure="fountain"), 1.0),
            (LieTrotter(), Parameter("time")),
        ]:
            with self.subTest(formula=formula, time=t):
                circuit = QuantumCircuit(4)
                circuit.append(PauliEvolutionGate(op, time=t, synthesis=formula), range(4))
                self.assertEqual(OptimizePauliLadders()(circuit), circuit)
