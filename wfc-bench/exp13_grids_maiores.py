"""Exp. 13: grids maiores (até 10x10) no simulador, com o tileset de dungeon (8 peças, estilo Minecraft).
QWFC ideal = gerador sequencial exato (simulação de statevector não cabe, mas a distribuição é a mesma). CWFC com propagação (AC-3) e reinício.
Chip: previsão pelo modelo de ruído do Exp. 12 (v = v_ideal * exp(-eps*G)), com G extrapolado pela lei de potência ajustada nos circuitos reais."""
import json, math, time, itertools
import numpy as np
from tiles import TILESETS
from core import is_valid, map_key
from exp05 import amostrador_seq
import cwfc

M = json.load(open("results/exp12_modelo_ruido.json")); EPS = {"costa": M["modelo2"]["costa"]["eps"], "direcional": M["modelo2"]["direcional"]["eps"]}
# G ≈ a * N^b (N = nº de casas), ajustado nos circuitos reais por nº de peças
GFIT = {4: (16.4, 1.6), 8: (70.0, 2.0)}


def estados(ts, R, C, pesos):
    n = ts.n; rows = np.array(list(itertools.product(range(n), repeat=C)), dtype=np.int16); w = ts.weights / ts.weights.sum() if pesos else np.ones(n)
    ok = np.ones(len(rows), dtype=bool)
    for c in range(C - 1): ok &= ts.H[rows[:, c], rows[:, c + 1]].astype(bool)
    rows = rows[ok]; wr = np.prod(w[rows], axis=1)
    T = np.ones((len(rows), len(rows)), dtype=bool)
    for c in range(C): T &= ts.V[rows[:, c][:, None], rows[:, c][None, :]].astype(bool)
    v = wr.copy()
    for _ in range(R - 1): v = (v @ T) * wr
    return float(v.sum())


def main():
    out = []; rng = np.random.default_rng(13)
    for tsn, sizes in (("costa", [3, 4, 5, 6, 8, 10]), ("direcional", [3, 4, 5, 6, 8, 10]), ("dungeon8", [2, 3, 4, 5, 6, 8, 10])):
        ts = TILESETS[tsn](); fam = "costa" if tsn.startswith("costa") else "direcional"
        for s in sizes:
            N = 2000 if s <= 6 else 1000; t0 = time.time()
            seq = amostrador_seq(ts, s, s, rng, N); vs = float(np.mean([is_valid(np.array(m).reshape(s, s), ts) for m in seq])); t_seq = (time.time() - t0) / N * 1000
            nc = 300 if s <= 6 else 100; t0 = time.time(); ok = 0; rst = 0
            for _ in range(nc):
                g, st = cwfc.wfc(ts, s, s, rng, backtrack=False)
                ok += g is not None and is_valid(g, ts); rst += st["restarts"]
            t_cw = (time.time() - t0) / nc * 1000
            a, b = GFIT[4 if ts.n == 4 else 8]; G = a * (s * s) ** b
            rej = None
            if ts.n ** s <= 40000 and s <= 6:
                try: rej = 1 / estados(ts, s, s, True)
                except MemoryError: rej = None
            r = {"tileset": tsn, "grid": f"{s}x{s}", "valid_seq": vs, "valid_cwfc": ok / nc, "reinicios_cwfc": rst / nc, "ms_seq": t_seq, "ms_cwfc": t_cw,
                 "tentativas_rejeicao": rej, "G_extrapolado": G, "valid_chip_previsto": vs * math.exp(-EPS[fam] * G)}
            out.append(r); print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}, flush=True)
            json.dump(out, open("results/exp13_grids_maiores.json", "w"), indent=1)


main()
