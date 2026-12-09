# HWFC condicionado em um circuito só, usando medição no meio do circuito.
# O mapa é dividido em blocos 2x2 e todos os blocos usam os mesmos 8 qubits:
# sorteia o bloco, mede, reinicia os qubits e passa para o próximo. Dentro do
# bloco os vizinhos são qubits (controles); vizinhos de blocos anteriores já
# foram medidos e entram por if_test nos bits clássicos.
# Como cada casa só depende da esquerda e da de cima, a distribuição ideal é a
# mesma do gerador sequencial (core.exact_sequential).
import itertools
import numpy as np
from qiskit import QuantumCircuit, QuantumRegister, ClassicalRegister
from qiskit.circuit.classical import expr
from core import NONE, conditional
from qwfc import _cell_angles
from qwfc_podado import mux_ry

B = 2  # lado do bloco


def _cond(bits, vals):
    # (bit0 == v0) and (bit1 == v1) ...
    e = None
    for b, v in zip(bits, vals):
        t = expr.lift(b) if v else expr.logic_not(b)
        e = t if e is None else expr.logic_and(e, t)
    return e


def build_circuit(ts, R, C):
    assert ts.n == 4 and R % B == 0 and C % B == 0
    q = QuantumRegister(2 * B * B, "q")
    c = ClassicalRegister(2 * R * C, "c")
    qc = QuantumCircuit(q, c)
    qb = lambda bi, bj: (q[2 * (bi * B + bj)], q[2 * (bi * B + bj) + 1])   # (lo, hi) no bloco
    cb = lambda i, j: (c[2 * (i * C + j)], c[2 * (i * C + j) + 1])         # (lo, hi) no mapa
    first = True
    for I in range(R // B):
        for J in range(C // B):
            if not first:
                qc.reset(q)
            first = False
            for bi in range(B):
                for bj in range(B):
                    i, j = I * B + bi, J * B + bj
                    lo, hi = qb(bi, bj)
                    qn, cn = [], []  # vizinhos quânticos e clássicos
                    if j > 0:
                        (qn if bj > 0 else cn).append(("left", qb(bi, bj - 1) if bj > 0 else cb(i, j - 1)))
                    if i > 0:
                        (qn if bi > 0 else cn).append(("top", qb(bi - 1, bj) if bi > 0 else cb(i - 1, j)))
                    ctrl = [x for _, (l, h) in qn for x in (l, h)]
                    clb = [x for _, (l, h) in cn for x in (l, h)]
                    for cv in itertools.product(range(4), repeat=len(cn)):
                        n_ang = 2 ** len(ctrl)
                        a_hi = np.zeros(n_ang); a_lo = np.zeros(2 * n_ang)
                        for s in range(n_ang):
                            vals = {"left": NONE, "top": NONE}
                            for k, (name, _) in enumerate(qn):
                                vals[name] = (s >> (2 * k)) & 3
                            for (name, _), v in zip(cn, cv):
                                vals[name] = v
                            p, _ = conditional(ts, vals["left"], vals["top"])
                            a_hi[s], a_lo[s], a_lo[n_ang + s] = _cell_angles(p)
                        if not cn:
                            mux_ry(qc, a_hi, hi, ctrl)
                            mux_ry(qc, a_lo, lo, ctrl + [hi])
                            continue
                        bits = [v >> k & 1 for v in cv for k in (0, 1)]
                        with qc.if_test(_cond(clb, bits)):
                            mux_ry(qc, a_hi, hi, ctrl)
                            mux_ry(qc, a_lo, lo, ctrl + [hi])
            for bi in range(B):
                for bj in range(B):
                    lo, hi = qb(bi, bj)
                    clo, chi = cb(I * B + bi, J * B + bj)
                    qc.measure(lo, clo); qc.measure(hi, chi)
    return qc
