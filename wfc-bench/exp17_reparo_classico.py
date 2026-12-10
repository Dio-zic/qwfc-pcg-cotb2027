"""Exp. 17: reparo clássico dos mapas inválidos devolvidos pelo chip (híbrido "amostra quântica + conserto clássico").

Usa as contagens já medidas do Exp. 7 (3 chips x 8 jobs, grids 2x2 e 2x3). Cada mapa inválido vira o mapa VÁLIDO mais
próximo (menor número de casas diferentes; empate resolvido pelo peso do mapa). Compara a distribuição resultante com o alvo
exato (mapas válidos com probabilidade proporcional aos pesos) usando a TVD, contra o simples descarte dos inválidos.
Não usa tempo de chip.
"""
import json, collections
import numpy as np
from tiles import TILESETS
from core import all_maps, exact_target, tvd
import qwfc

W = "results/"
jobs = json.load(open(W + "exp07_jobs.json"))["jobs"]; cont = json.load(open(W + "exp07_counts.json"))
acc = collections.defaultdict(lambda: collections.defaultdict(float)); n_job = collections.Counter()
info = {}
for j in jobs:
    cs = cont[j["job_id"]]["counts"]
    for caso, counts in zip(j["casos"], cs):
        chave = (j["backend"], caso["tileset"], caso["grid"]); n_job[chave] += 1
        R, C = map(int, caso["grid"].split("x")); ts = TILESETS[caso["tileset"]]()
        if chave not in info:
            alvo = exact_target(ts, R, C); maps = all_maps(R, C, ts.n); gm = maps.reshape(-1, R, C)
            ok = np.ones(len(maps), bool)
            if C > 1: ok &= ts.H[gm[:, :, :-1], gm[:, :, 1:]].all(axis=(1, 2)).astype(bool)
            if R > 1: ok &= ts.V[gm[:, :-1, :], gm[:, 1:, :]].all(axis=(1, 2)).astype(bool)
            validos = maps[ok]; peso = np.prod(ts.weights[validos], axis=1)
            info[chave] = (alvo, validos, peso, R, C)
        acc[chave][id(counts)] = counts
res = []
for chave, d in acc.items():
    alvo, validos, peso, R, C = info[chave]; ts = TILESETS[chave[1]]()
    bruto = collections.Counter(); rep = collections.Counter(); tot = nv = trocas = 0
    for counts in d.values():
        for b, c in counts.items():
            g = tuple(int(x) for x in qwfc.bitstring_to_grid(b.replace(" ", ""), R, C).ravel()); tot += c
            if g in alvo: bruto[g] += c; rep[g] += c; nv += c; continue
            dist = (validos != np.array(g)).sum(axis=1); m = dist.min(); cand = np.where(dist == m)[0]
            melhor = cand[np.argmax(peso[cand])]; rep[tuple(int(x) for x in validos[melhor])] += c; trocas += c * m
    pb = {k: v / nv for k, v in bruto.items()}; pr = {k: v / tot for k, v in rep.items()}
    res.append({"chip": chave[0], "tileset": chave[1], "grid": chave[2], "jobs": n_job[chave], "validos_brutos": nv / tot,
                "tvd_so_validos": tvd(pb, alvo), "tvd_reparado": tvd(pr, alvo), "casas_alteradas_por_mapa": trocas / tot})
json.dump(res, open(W + "exp17_reparo.json", "w"), indent=1, ensure_ascii=False)
for r in res: print(r["chip"], r["tileset"], r["grid"], r["jobs"], *(round(r[k], 3) for k in ("validos_brutos", "tvd_so_validos", "tvd_reparado", "casas_alteradas_por_mapa")))
