"""WFC quântico (QWFC), segundo a ideia de Heese (2024).

Cada casa usa ceil(log2(n)) qubits (aqui 2 qubits para 4 peças). As casas são
processadas linha a linha. Para cada casa, rotações Ry *uniformemente controladas*
pelos qubits do vizinho da esquerda e do de cima preparam, em superposição, a
distribuição condicional das peças permitidas. Uma medição (shot) = um mapa.

Escolha de projeto (conferir com o artigo): se a combinação de vizinhos não
admite nenhuma peça (contradição), a casa recebe distribuição uniforme e o mapa
sai inválido, sendo contado como contradição.

entangle=False é a ablação sem emaranhamento: cada casa recebe só a distribuição
marginal dos pesos, sem portas controladas.
"""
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
    """2 qubits: hi = bit mais significativo da peça, lo = menos significativo."""
    p0, p1, p2, p3 = probs
    th_hi = _angle(p2 + p3)
    th_lo0 = _angle(p1 / (p0 + p1)) if p0 + p1 > 0 else 0.0
    th_lo1 = _angle(p3 / (p2 + p3)) if p2 + p3 > 0 else 0.0
    return th_hi, th_lo0, th_lo1


def build_circuit(ts, R, C, entangle=True, measure=True):
    if ts.n != 4:
        return build_circuit_gen(ts, R, C, entangle, measure)
    nq = 2 * R * C
    qc = QuantumCircuit(nq, nq if measure else 0)
    q = lambda i, j: (2 * (i * C + j), 2 * (i * C + j) + 1)  # (lo, hi)
    for i in range(R):
        for j in range(C):
            lo, hi = q(i, j)
            nbrs = []
            if entangle and j > 0: nbrs.append(("left", q(i, j - 1)))
            if entangle and i > 0: nbrs.append(("top", q(i - 1, j)))
            ctrl = [b for _, (l, h) in nbrs for b in (l, h)]  # controles, LSB primeiro
            n_ang = 2 ** len(ctrl)
            a_hi = np.zeros(n_ang); a_lo0 = np.zeros(n_ang); a_lo1 = np.zeros(n_ang)
            for s in range(n_ang):
                # decodifica o estado dos controles s -> peças dos vizinhos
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
                # lo depende dos vizinhos e do hi da própria casa (hi = controle mais alto)
                qc.append(UCRYGate(list(a_lo0) + list(a_lo1)), [lo] + ctrl + [hi])
            else:
                qc.ry(a_hi[0], hi)
                qc.cry(a_lo1[0], hi, lo)
                qc.x(hi); qc.cry(a_lo0[0], hi, lo); qc.x(hi)
    if measure:
        qc.measure(range(nq), range(nq))
    return qc


def bitstring_to_grid(bits, R, C, b=2):
    """bits no formato do Qiskit (qubit 0 à direita)."""
    if b != 2:
        return bitstring_to_grid_gen(bits, R, C, b)
    b = bits[::-1]
    g = np.empty((R, C), dtype=int)
    for k in range(R * C):
        g[divmod(k, C)] = int(b[2 * k]) + 2 * int(b[2 * k + 1])
    return g


def exact_distribution(ts, R, C, entangle=True):
    """Probabilidades exatas do circuito (statevector). Útil para validar o circuito."""
    from qiskit.quantum_info import Statevector
    qc = build_circuit(ts, R, C, entangle=entangle, measure=False)
    probs = Statevector.from_instruction(qc).probabilities_dict()
    out = {}
    for bits, p in probs.items():
        if p > 1e-14:
            g = bitstring_to_grid(bits, R, C)
            out[tuple(int(x) for x in g.ravel())] = float(p)
    return out


def bits_por_casa(n):
    return max(1, math.ceil(math.log2(n)))


def build_circuit_gen(ts, R, C, entangle=True, measure=True):
    """Versão geral: b = ceil(log2 n) qubits por casa (n peças, n potência de 2). Para cada casa, b rotações Ry
    uniformemente controladas, do bit mais significativo ao menos, controladas pelos vizinhos (esquerda e cima)
    e pelos bits mais significativos já decididos da própria casa. Para n = 4 dá a mesma distribuição do circuito original."""
    b = bits_por_casa(ts.n); assert ts.n == 2 ** b
    nq = b * R * C
    qc = QuantumCircuit(nq, nq if measure else 0)
    qs = lambda i, j: [b * (i * C + j) + k for k in range(b)]  # LSB primeiro
    for i in range(R):
        for j in range(C):
            own = qs(i, j)
            nbrs = []
            if entangle and j > 0: nbrs.append(("left", qs(i, j - 1)))
            if entangle and i > 0: nbrs.append(("top", qs(i - 1, j)))
            ctrl = [x for _, qq in nbrs for x in qq]
            ns = 2 ** len(ctrl)
            probs = {}
            for s in range(ns):
                vals = {"left": NONE, "top": NONE}
                for k, (name, _) in enumerate(nbrs):
                    vals[name] = (s >> (b * k)) & (2 ** b - 1)
                if entangle:
                    p, _ = conditional(ts, vals["left"], vals["top"])
                else:
                    p = ts.weights / ts.weights.sum()
                probs[s] = p
            used = []  # bits mais significativos já tratados (qubits), do MSB ao menos
            for lvl in range(b):
                bit = b - 1 - lvl  # índice do bit tratado agora
                nh = 2 ** lvl
                ang = np.zeros(ns * nh)
                for s in range(ns):
                    p = probs[s]
                    for h in range(nh):  # h: valores dos bits já tratados, bit k de h = k-ésimo tratado
                        # peças cujos bits mais significativos coincidem com h
                        num = den = 0.0
                        for t in range(ts.n):
                            if all(((t >> (b - 1 - k)) & 1) == ((h >> k) & 1) for k in range(lvl)):
                                den += p[t]
                                if (t >> bit) & 1: num += p[t]
                        ang[s + ns * h] = _angle(num / den) if den > 0 else 0.0
                tgt = own[bit]; cs = ctrl + used
                if cs:
                    qc.append(UCRYGate(list(ang)), [tgt] + cs)
                else:
                    qc.ry(ang[0], tgt)
                used.append(tgt)
    if measure:
        qc.measure(range(nq), range(nq))
    return qc


def bitstring_to_grid_gen(bits, R, C, b):
    bb = bits[::-1]
    g = np.empty((R, C), dtype=int)
    for k in range(R * C):
        g[divmod(k, C)] = sum(int(bb[b * k + m]) << m for m in range(b))
    return g
