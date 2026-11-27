"""Checks the Qiskit stack: QAOA chooses the cheaper of two paths (exactly one)."""
import qiskit, qiskit_aer, qiskit_optimization, qiskit_algorithms
from qiskit.primitives import StatevectorSampler
from qiskit_algorithms import QAOA
from qiskit_algorithms.optimizers import COBYLA
from qiskit_optimization import QuadraticProgram
from qiskit_optimization.algorithms import MinimumEigenOptimizer

print("qiskit", qiskit.__version__, "| aer", qiskit_aer.__version__,
      "| optimization", qiskit_optimization.__version__,
      "| algorithms", qiskit_algorithms.__version__)

qp = QuadraticProgram()
qp.binary_var("x0")  # path A, cost 3
qp.binary_var("x1")  # path B, cost 2
qp.minimize(linear={"x0": 3, "x1": 2})
qp.linear_constraint({"x0": 1, "x1": 1}, "==", 1)

result = MinimumEigenOptimizer(
    QAOA(StatevectorSampler(seed=11), COBYLA(maxiter=50), reps=1)
).solve(qp)
print("solution", result.x, "cost", result.fval)
assert list(result.x) == [0.0, 1.0], "QAOA smoke test failed"
print("Smoke test passed.")
