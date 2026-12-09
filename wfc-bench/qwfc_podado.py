# QWFC com as rotações multiplexadas podadas.
# O UCRYGate usa 2^k CX para k controles, mesmo quando quase todos os ângulos
# se repetem. Aqui o ângulo de cada estado dos controles é escrito como soma
# de termos de paridade (transformada de Walsh); só os termos diferentes de
# zero entram no circuito, e os CX servem só para trocar de paridade.
# Estados dos controles que nunca acontecem (probabilidade zero) aceitam
# qualquer ângulo; com podar_impossiveis=True eles são escolhidos para zerar o
# maior número de termos. A distribuição é a mesma do qwfc.build_circuit.
import numpy as np
from qiskit import QuantumCircuit
from core import NONE, conditional, exact_sequential
from qwfc import _cell_angles

TOL = 1e-12


def walsh(a):
    # a[s] = sum_m th[m] * (-1)^popcount(s & m)
    th = np.array(a, dtype=float)
    h = 1
    while h < len(th):
        for i in range(0, len(th), 2 * h):
            x, y = th[i:i + h].copy(), th[i + h:i + 2 * h].copy()
            th[i:i + h], th[i + h:i + 2 * h] = x + y, x - y
        h *= 2
    return th / len(th)


def _pc(m):
    return bin(m).count("1")


def terms(angles, care=None):
    # termos (máscara, ângulo) que reproduzem angles[s] nos estados com care[s]
    th = walsh(angles)
    full = [(m, th[m]) for m in range(len(th)) if abs(th[m]) > TOL]
    if care is None or care.all():
        return full
    b = np.asarray(angles)[care]
    rows = np.nonzero(care)[0]
    M = lambda S: np.array([[(-1) ** _pc(r & m) for m in S] for r in rows], dtype=float)

    def solve(S):
        if not S:
            return [] if np.allclose(b, 0, atol=1e-9) else None
        x = np.linalg.lstsq(M(S), b, rcond=None)[0]
        return x if np.allclose(M(S) @ x, b, atol=1e-9) else None

    S = list(range(len(angles)))
    # tenta tirar primeiro os termos que envolvem mais controles (mais CX)
    for m in sorted(S, key=lambda m: (-_pc(m), -m)):
        T = [x for x in S if x != m]
        if solve(T) is not None:
            S = T
    x = solve(S)
    out = [(m, v) for m, v in zip(S, x) if abs(v) > TOL]
    return out if len(out) < len(full) else full


def mux_ry(qc, angles, target, ctrl, care=None):
    # RY(angles[s]) no alvo, onde s é o estado dos controles (ctrl[0] = bit menos significativo)
    tl = sorted(terms(angles, care), key=lambda t: _gray_rank(t[0]))  # ordem de Gray
    cur = 0
    for m, ang in tl:
        diff = cur ^ m
        for b in range(len(ctrl)):
            if diff >> b & 1:
                qc.cx(ctrl[b], target)
        qc.ry(ang, target)
        cur = m
    for b in range(len(ctrl)):
        if cur >> b & 1:
            qc.cx(ctrl[b], target)


def _gray_rank(m):
    # posição de m na sequência de Gray (inverso de g = i ^ (i >> 1))
    i = 0
    while m:
        i ^= m
        m >>= 1
    return i


def build_circuit(ts, R, C, measure=True, podar_impossiveis=False):
    assert ts.n == 4
    dist = exact_sequential(ts, R, C) if podar_impossiveis else None
    nq = 2 * R * C
    qc = QuantumCircuit(nq, nq if measure else 0)
    q = lambda i, j: (2 * (i * C + j), 2 * (i * C + j) + 1)  # (lo, hi)
    for i in range(R):
        for j in range(C):
            lo, hi = q(i, j)
            nbrs = []
            if j > 0: nbrs.append(("left", q(i, j - 1)))
            if i > 0: nbrs.append(("top", q(i - 1, j)))
            ctrl = [b for _, (l, h) in nbrs for b in (l, h)]
            n_ang = 2 ** len(ctrl)
            a_hi = np.zeros(n_ang); a_lo = np.zeros(2 * n_ang)
            for s in range(n_ang):
                vals = {"left": NONE, "top": NONE}
                for k, (name, _) in enumerate(nbrs):
                    vals[name] = ((s >> (2 * k)) & 1) | (((s >> (2 * k + 1)) & 1) << 1)
                p, _ = conditional(ts, vals["left"], vals["top"])
                a_hi[s], a_lo[s], a_lo[n_ang + s] = _cell_angles(p)
            care_hi = care_lo = None
            if dist is not None:
                # probabilidade de cada estado dos controles (e do hi) chegar a esta casa
                care_hi = np.zeros(n_ang); care_lo = np.zeros(2 * n_ang)
                cells = [(i * C + j - 1) if name == "left" else ((i - 1) * C + j) for name, _ in nbrs]
                for mp, p in dist.items():
                    s = 0
                    for k, c in enumerate(cells):
                        s |= mp[c] << (2 * k)
                    care_hi[s] += p
                    care_lo[(mp[i * C + j] >> 1) * n_ang + s] += p
                care_hi, care_lo = care_hi > 1e-12, care_lo > 1e-12
            mux_ry(qc, a_hi, hi, ctrl, care_hi)
            mux_ry(qc, a_lo, lo, ctrl + [hi], care_lo)  # hi é o controle mais alto
    if measure:
        qc.measure(range(nq), range(nq))
    return qc
