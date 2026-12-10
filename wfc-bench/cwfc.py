"""WFC clássico (CWFC).

- sequential(): gerador local em ordem fixa, sem propagação. É o 'gêmeo clássico'
  exato do circuito QWFC e serve de controle para H1.
- wfc(): WFC no estilo Gumin: escolhe a casa de menor entropia, colapsa pelos pesos
  e propaga restrições (AC-3). Em contradição, reinicia (restart) ou faz
  backtracking (Karth & Smith), conforme o parâmetro `backtrack`.
"""
import math
import numpy as np
from core import NONE, conditional


def sequential(ts, R, C, rng):
    g = np.full((R, C), NONE, dtype=int)
    contra = False
    for i in range(R):
        for j in range(C):
            left = g[i, j - 1] if j > 0 else NONE
            top = g[i - 1, j] if i > 0 else NONE
            p, c = conditional(ts, left, top)
            contra |= c
            g[i, j] = rng.choice(ts.n, p=p)
    return g, {"contradictions": int(contra)}


def _neighbors(R, C, i, j):
    # (vi, vj, matriz que diz quais peças do vizinho são compatíveis com a peça daqui)
    if j + 1 < C: yield i, j + 1, "H", False
    if j - 1 >= 0: yield i, j - 1, "H", True
    if i + 1 < R: yield i + 1, j, "V", False
    if i - 1 >= 0: yield i - 1, j, "V", True


def _propagate(ts, dom, R, C, start):
    stack = list(start)
    while stack:
        i, j = stack.pop()
        here = dom[i, j]
        for vi, vj, d, rev in _neighbors(R, C, i, j):
            M = ts.H if d == "H" else ts.V
            # suporte: peças do vizinho compatíveis com alguma peça ainda possível aqui
            sup = (M[here].any(axis=0) if not rev else M[:, here].any(axis=1)).astype(bool)
            new = dom[vi, vj] & sup
            if not new.any():
                return False
            if (new != dom[vi, vj]).any():
                dom[vi, vj] = new
                stack.append((vi, vj))
    return True


def _pick_cell(ts, dom, rng):
    best, best_h = None, math.inf
    R, C, _ = dom.shape
    for i in range(R):
        for j in range(C):
            k = dom[i, j].sum()
            if k <= 1:
                continue
            w = ts.weights[dom[i, j]]
            p = w / w.sum()
            h = -(p * np.log(p)).sum() + 1e-6 * rng.random()  # desempate aleatório
            if h < best_h:
                best, best_h = (i, j), h
    return best


def wfc(ts, R, C, rng, backtrack=False, max_restarts=1000):
    stats = {"contradictions": 0, "backtracks": 0, "restarts": 0}
    for _ in range(max_restarts):
        dom = np.ones((R, C, ts.n), dtype=bool)
        trail = []  # pilha de (domínios salvos, casa, peça escolhida)
        failed = False
        while True:
            cell = _pick_cell(ts, dom, rng)
            if cell is None:
                g = dom.argmax(axis=2)
                return g, stats
            i, j = cell
            w = ts.weights * dom[i, j]
            t = rng.choice(ts.n, p=w / w.sum())
            saved = dom.copy()
            dom[i, j] = False
            dom[i, j, t] = True
            if _propagate(ts, dom, R, C, [(i, j)]):
                trail.append((saved, i, j, t))
                continue
            stats["contradictions"] += 1
            if not backtrack:
                failed = True
                break
            # backtracking: desfaz a escolha, proíbe a peça e tenta de novo,
            # voltando mais níveis se necessário
            dom = saved
            dom[i, j, t] = False
            while True:
                stats["backtracks"] += 1
                if dom[i, j].any() and _propagate(ts, dom, R, C, [(i, j)]):
                    break
                if not trail:
                    return None, stats  # problema sem solução
                dom, i, j, t = trail.pop()
                dom[i, j, t] = False
        if failed:
            stats["restarts"] += 1
    return None, stats
