"""Verifica que o circuito podado (estados impossíveis) tem a mesma distribuição do original: TVD entre vetores de estado.
Resultado de 10/12/2026: costa 2x2 1,0e-15, 2x3 1,6e-15, 3x3 3,1e-15; direcional 2x2 6,2e-16, 2x3 8,2e-16, 3x3 1,6e-15."""
import numpy as np
from qiskit.quantum_info import Statevector
from tiles import TILESETS
import qwfc
from exp16_lib import build_circuit_sem_estados_impossiveis


def probs(qc):
    qc = qc.remove_final_measurements(inplace=False) if qc.num_clbits else qc
    return Statevector.from_instruction(qc).probabilities()


for t in ("costa", "direcional"):
    for g in ("2x2", "2x3", "3x3"):
        R, C = map(int, g.split("x")); ts = TILESETS[t]()
        a = probs(qwfc.build_circuit(ts, R, C)); b = probs(build_circuit_sem_estados_impossiveis(ts, R, C))
        print(t, g, 0.5 * np.abs(a - b).sum(), flush=True)
