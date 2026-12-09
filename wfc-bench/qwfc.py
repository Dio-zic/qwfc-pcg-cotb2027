# QWFC baseado em Heese (2024): 2 qubits por casa (4 peças), casas em ordem
# linha a linha. Cada casa recebe rotações Ry controladas pelos qubits da
# casa da esquerda e da de cima. Cada shot medido é um mapa.
#
# Contradição: se os vizinhos não permitem nenhuma peça, a casa fica uniforme
# e o mapa sai inválido.
# entangle=False -> ablação: sem portas controladas, cada casa só com os pesos.
import itertools
import math
import numpy as np
from qiskit import QuantumCircuit
from qiskit.circuit.library import UCRYGate
from core import NONE, conditional


def _angle(p1):
    p1 = min(max(p1, 0.0), 1.0)
    return 2 * math.asin(math.sqrt(p1))


def _cell_angles(probs):
    # hi = bit mais significativo da peça, lo = menos significativo
    p0, p1, p2, p3 = probs
    th_hi = _angle(p2 + p3)
    th_lo0 = _angle(p1 / (p0 + p1)) if p0 + p1 > 0 else 0.0
    th_lo1 = _angle(p3 / (p2 + p3)) if p2 + p3 > 0 else 0.0
    return th_hi, th_lo0, th_lo1


def build_circuit(ts, R, C, entangle=True, measure=True):
    assert ts.n == 4, "esta versão usa 2 qubits por casa (4 peças)"
    nq = 2 * R * C
    qc = QuantumCircuit(nq, nq if measure else 0)
    q = lambda i, j: (2 * (i * C + j), 2 * (i * C + j) + 1)  # (lo, hi)
    for i in range(R):
        for j in range(C):
            lo, hi = q(i, j)
            nbrs = []
            if entangle and j > 0: nbrs.append(("left", q(i, j - 1)))
            if entangle and i > 0: nbrs.append(("top", q(i - 1, j)))
            ctrl = [b for _, (l, h) in nbrs for b in (l, h)]  # LSB primeiro
            n_ang = 2 ** len(ctrl)
            a_hi = np.zeros(n_ang); a_lo0 = np.zeros(n_ang); a_lo1 = np.zeros(n_ang)
            for s in range(n_ang):
                # estado s dos controles -> peças dos vizinhos
                vals = {"left": NONE, "top": NONE}
                for k, (name, _) in enumerate(nbrs):
                    vals[name] = ((s >> (2 * k)) & 1) | (((s >> (2 * k + 1)) & 1) << 1)
                if entangle:
                    p, _ = conditional(ts, vals["left"], vals["top"])
                else:
                    p = ts.weights / ts.weights.sum()
                a_hi[s], a_lo0[s], a_lo1[s] = _cell_angles(p)
            if ctrl:
                qc.append(UCRYGate(list(a_hi)), [hi] + ctrl)
                # lo também depende do hi da própria casa (último controle)
                qc.append(UCRYGate(list(a_lo0) + list(a_lo1)), [lo] + ctrl + [hi])
            else:
                qc.ry(a_hi[0], hi)
                qc.cry(a_lo1[0], hi, lo)
                qc.x(hi); qc.cry(a_lo0[0], hi, lo); qc.x(hi)
    if measure:
        qc.measure(range(nq), range(nq))
    return qc


def bitstring_to_grid(bits, R, C):
    b = bits[::-1]  # no Qiskit o qubit 0 fica à direita
    g = np.empty((R, C), dtype=int)
    for k in range(R * C):
        g[divmod(k, C)] = int(b[2 * k]) + 2 * int(b[2 * k + 1])
    return g


def exact_distribution(ts, R, C, entangle=True):
    # probabilidades exatas pelo statevector, para conferir o circuito
    from qiskit.quantum_info import Statevector
    qc = build_circuit(ts, R, C, entangle=entangle, measure=False)
    probs = Statevector.from_instruction(qc).probabilities_dict()
    out = {}
    for bits, p in probs.items():
        if p > 1e-14:
            g = bitstring_to_grid(bits, R, C)
            out[tuple(int(x) for x in g.ravel())] = float(p)
    return out
