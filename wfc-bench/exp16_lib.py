"""Funções do Exp. 16: circuito podado, código das peças e contagem de portas."""
import itertools, math
import numpy as np
from qiskit.circuit.library import UCRYGate
from tiles import TILESETS, Tileset
from core import exact_sequential, is_valid
import qwfc

_UCRY = UCRYGate


def _hadamard_gray(k):
    n = 2 ** k
    g = [i ^ (i >> 1) for i in range(n)]
    return np.array([[(-1) ** bin(j & g[i]).count("1") for j in range(n)] for i in range(n)], float)


def trunca(theta, tau):
    """Zera os coeficientes pequenos da decomposição de rotações uniformemente controladas (Möttönen)."""
    th = np.asarray(theta, float); k = int(round(math.log2(len(th))))
    if k == 0 or tau <= 0: return list(th)
    M = _hadamard_gray(k); alfa = M.T @ th / len(th)
    alfa[np.abs(alfa) < tau] = 0.0
    return list(M @ alfa)


def com_poda(tau):
    """Faz o qwfc.build_circuit usar rotações podadas com limiar tau (restaura com sem_poda())."""
    qwfc.UCRYGate = lambda ang: _UCRY(trunca(ang, tau))


def sem_poda():
    qwfc.UCRYGate = _UCRY


def permuta(ts, perm):
    """Novo tileset em que a peça k é a peça perm[k] do original (muda só o código de bits)."""
    p = list(perm)
    return Tileset(ts.name + "_cod" + "".join(map(str, p)), tuple(ts.names[i] for i in p), ts.weights[p], ts.H[np.ix_(p, p)], ts.V[np.ix_(p, p)])


def robustez_a_erro_de_bit(ts, R, C):
    """Probabilidade de o mapa continuar válido depois de inverter 1 bit sorteado (mapas do gerador ideal)."""
    d = exact_sequential(ts, R, C); b = 2; tot = 0.0
    for m, p in d.items():
        g = np.array(m).reshape(R, C); ok = 0; n = 0
        for i in range(R):
            for j in range(C):
                for bit in range(b):
                    h = g.copy(); h[i, j] ^= (1 << bit); ok += is_valid(h, ts); n += 1
        tot += p * ok / n
    return tot


def melhor_e_pior_codigo(ts, R, C):
    r = {tuple(pm): robustez_a_erro_de_bit(permuta(ts, pm), R, C) for pm in itertools.permutations(range(4))}
    return r


# ---- poda por combinações impossíveis ("don't care"): ângulos de estados de controle que nunca ocorrem ficam livres
from scipy.optimize import linprog
from qiskit import QuantumCircuit
from core import NONE, conditional
from qwfc import _cell_angles


def _esparsifica(theta, livres):
    """Escolhe os ângulos livres para que a decomposição de Möttönen tenha o maior número possível de coeficientes nulos (LP em L1)."""
    th = np.array(theta, float); n = len(th); k = int(round(math.log2(n)))
    if k == 0 or not livres: return list(th)
    M = _hadamard_gray(k); T = M.T / n  # alfa = T @ theta
    fixo = [i for i in range(n) if i not in livres]; L = sorted(livres)
    c0 = T[:, fixo] @ th[fixo]; TL = T[:, L]
    m = len(L)  # variáveis: theta_L (m, livres de sinal), t (n) com |alfa| <= t
    cost = np.concatenate([np.zeros(m), np.ones(n)])
    A = np.block([[TL, -np.eye(n)], [-TL, -np.eye(n)]]); b = np.concatenate([-c0, c0])
    r = linprog(cost, A_ub=A, b_ub=b, bounds=[(-math.pi, math.pi)] * m + [(0, None)] * n, method="highs")
    if r.status != 0: return list(th)
    th[L] = r.x[:m]; alfa = T @ th; alfa[np.abs(alfa) < 1e-7] = 0.0
    return list(M @ alfa)


def build_circuit_sem_estados_impossiveis(ts, R, C):
    """Mesma distribuição do qwfc.build_circuit (4 peças), mas com rotações podadas nos estados de vizinhos que nunca ocorrem."""
    d = exact_sequential(ts, R, C)
    alc = collections_defaultdict()
    for m, p in d.items():
        if p < 1e-12: continue
        g = np.array(m).reshape(R, C)
        for i in range(R):
            for j in range(C): alc[(i, j)].add((int(g[i, j - 1]) if j > 0 else NONE, int(g[i - 1, j]) if i > 0 else NONE))
    qc = QuantumCircuit(2 * R * C, 2 * R * C); q = lambda i, j: (2 * (i * C + j), 2 * (i * C + j) + 1)
    for i in range(R):
        for j in range(C):
            lo, hi = q(i, j); nbrs = []
            if j > 0: nbrs.append("left")
            if i > 0: nbrs.append("top")
            ctrl = [b for k, nm in enumerate(nbrs) for b in q(i, j - 1) if nm == "left"] if False else []
            for nm in nbrs: ctrl += list(q(i, j - 1) if nm == "left" else q(i - 1, j))
            ns = 2 ** len(ctrl); a_hi = np.zeros(ns); a_lo0 = np.zeros(ns); a_lo1 = np.zeros(ns); liv_hi = set(); liv_lo0 = set(); liv_lo1 = set()
            for s in range(ns):
                vals = {"left": NONE, "top": NONE}
                for k, nm in enumerate(nbrs): vals[nm] = ((s >> (2 * k)) & 1) | (((s >> (2 * k + 1)) & 1) << 1)
                p, _ = conditional(ts, vals["left"], vals["top"]); a_hi[s], a_lo0[s], a_lo1[s] = _cell_angles(p)
                if (vals["left"], vals["top"]) not in alc[(i, j)]: liv_hi.add(s); liv_lo0.add(s); liv_lo1.add(s)
                else:
                    if p[0] + p[1] <= 0: liv_lo0.add(s)
                    if p[2] + p[3] <= 0: liv_lo1.add(s)
            if ctrl:
                qc.append(_UCRY(_esparsifica(list(a_hi), liv_hi)), [hi] + ctrl)
                lista = list(a_lo0) + list(a_lo1); liv = set(liv_lo0) | {s + ns for s in liv_lo1}
                qc.append(_UCRY(_esparsifica(lista, liv)), [lo] + ctrl + [hi])
            else:
                qc.ry(a_hi[0], hi); qc.cry(a_lo1[0], hi, lo); qc.x(hi); qc.cry(a_lo0[0], hi, lo); qc.x(hi)
    qc.measure(range(2 * R * C), range(2 * R * C)); return qc


import collections


def collections_defaultdict():
    return collections.defaultdict(set)
