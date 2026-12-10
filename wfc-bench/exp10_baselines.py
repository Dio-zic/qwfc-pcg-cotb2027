"""Exp. 10: baselines de geração procedural sem WFC e custo teórico de uma busca de Grover.

Gerador por rejeição ("sorteio aleatório + filtro"): sorteia cada casa de forma independente pelos pesos e rejeita mapas inválidos.
Probabilidade de sucesso exata por matriz de transferência sobre as linhas; tentativas esperadas = 1/p.
Grover (teórico, não executado): iterações ~ (pi/4) sqrt(N/M), N = n^(RC) mapas possíveis, M = mapas válidos (contagem exata).
"""
import json, itertools, math
import numpy as np
from tiles import TILESETS


def linhas(n, C):
    return np.array(list(itertools.product(range(n), repeat=C)), dtype=np.int16)


def estados(ts, R, C, pesos):
    n = ts.n; rows = linhas(n, C); w = ts.weights / ts.weights.sum() if pesos else np.ones(n)
    ok = np.ones(len(rows), dtype=bool)
    for c in range(C - 1): ok &= ts.H[rows[:, c], rows[:, c + 1]].astype(bool)
    rows = rows[ok]; wr = np.prod(w[rows], axis=1)
    T = np.ones((len(rows), len(rows)), dtype=bool)
    for c in range(C): T &= ts.V[rows[:, c][:, None], rows[:, c][None, :]].astype(bool)
    v = wr.copy()
    for _ in range(R - 1): v = (v @ T) * wr
    return float(v.sum())


def main():
    out = []
    for tsn, grids in (("costa", [(2, 2), (2, 3), (3, 3), (4, 4), (5, 5)]), ("direcional", [(2, 2), (2, 3), (3, 3), (4, 4), (5, 5)]),
                       ("costa8", [(2, 2), (2, 3), (3, 3), (4, 4)]), ("direcional8", [(2, 2), (2, 3), (3, 3), (4, 4)])):
        ts = TILESETS[tsn]()
        for R, C in grids:
            p = estados(ts, R, C, True) if ts.n ** C <= 4096 else None
            Mc = estados(ts, R, C, False) if p is not None else None  # contagem de mapas válidos
            Ntot = ts.n ** (R * C)
            if p is None: continue
            r = {"tileset": tsn, "grid": f"{R}x{C}", "mapas_possiveis": Ntot, "mapas_validos": Mc, "fracao_valida_uniforme": Mc / Ntot,
                 "p_sucesso_rejeicao": p, "tentativas_rejeicao": 1 / p,
                 "iteracoes_grover": math.pi / 4 * math.sqrt(Ntot / Mc), "qubits_grover": ts.n.bit_length() - 1 and (math.ceil(math.log2(ts.n)) * R * C)}
            out.append(r); print(tsn, r["grid"], f"validos={Mc:.4g} p_rej={p:.3g} tentativas={1/p:.3g} grover={r['iteracoes_grover']:.3g}")
    json.dump(out, open("results/exp10_baselines.json", "w"), indent=1)


main()
