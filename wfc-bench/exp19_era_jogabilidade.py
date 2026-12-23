"""Exp. 19: variedade (ERA) e jogabilidade dos mapas do dungeon8, CWFC x ordem fixa (QWFC ideal).

Sem chip. Para cada tamanho: 400 mapas válidos do CWFC (AC-3, min-entropia) e 400 mapas
válidos da ordem fixa (= distribuição que o circuito ideal prepara, condicionada a ser válido).
Descritores ERA (Smith & Whitehead): densidade de chão e fragmentação (nº de regiões
de chão). Também: entropia de peças, divergência de Jensen-Shannon (JS) dos padrões 2x2
em relação ao CWFC, cobertura da grade ERA (10x10 células) e jogabilidade.
python exp19_era_jogabilidade.py -> results/exp19_era_jogabilidade.json
"""
import json, math, collections
import numpy as np
from tiles import TILESETS
from core import is_valid
from exp05 import amostrador_seq
import cwfc

ts = TILESETS["dungeon8"](); NM = list(ts.names)
WALK = {NM.index(x) for x in ("Chão", "Baú", "Ponte")}; BAU = NM.index("Baú")
N = 400


def regioes(g):
    R, C = g.shape; vis = np.zeros(g.shape, bool); cs = []
    for i in range(R):
        for j in range(C):
            if g[i, j] in WALK and not vis[i, j]:
                st = [(i, j)]; vis[i, j] = True; c = []
                while st:
                    a, b = st.pop(); c.append((a, b))
                    for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        x, y = a + da, b + db
                        if 0 <= x < R and 0 <= y < C and g[x, y] in WALK and not vis[x, y]:
                            vis[x, y] = True; st.append((x, y))
                cs.append(c)
    return cs


def desc(g):
    cs = regioes(g); R, C = g.shape
    dens = sum(len(c) for c in cs) / g.size
    frag = len(cs)
    cnt = np.bincount(g.ravel(), minlength=ts.n) / g.size
    ent = -sum(p * math.log2(p) for p in cnt if p > 0)
    baus = [(i, j) for i in range(R) for j in range(C) if g[i, j] == BAU]
    ok_bau = None
    if baus and cs:
        mx = set(max(cs, key=len)); ok_bau = all(b in mx for b in baus)
    return dens, frag, ent, len(cs) == 1, ok_bau, bool(baus)


def padroes(maps):
    c = collections.Counter()
    for g in maps:
        R, C = g.shape
        for i in range(R - 1):
            for j in range(C - 1):
                c[(g[i, j], g[i, j + 1], g[i + 1, j], g[i + 1, j + 1])] += 1
    return c


def js(c1, c2):
    ks = set(c1) | set(c2); t1 = sum(c1.values()); t2 = sum(c2.values()); s = 0.0
    for k in ks:
        p = c1.get(k, 0) / t1; q = c2.get(k, 0) / t2; m = (p + q) / 2
        if p: s += 0.5 * p * math.log2(p / m)
        if q: s += 0.5 * q * math.log2(q / m)
    return s


def boot(x, f=np.mean, B=500, rng=None):
    x = np.asarray(x, float); r = np.random.default_rng(5)
    v = [f(x[r.integers(0, len(x), len(x))]) for _ in range(B)]
    return [float(f(x)), float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]


def resumo(maps):
    D = [desc(g) for g in maps]
    dens = [d[0] for d in D]; frag = [d[1] for d in D]; ent = [d[2] for d in D]
    um = [d[3] for d in D]; com = [d[5] for d in D]; okb = [d[4] for d in D if d[4] is not None]
    H, _, _ = np.histogram2d(dens, np.minimum(frag, 10), bins=[10, 10], range=[[0, 1], [0, 10.0001]])
    return {"n": len(maps),
            "densidade_chao": boot(dens), "regioes_de_chao": boot(frag), "entropia_de_pecas_bits": boot(ent),
            "uma_unica_regiao_%": 100 * boot(um)[0], "uma_unica_regiao_ic": [100 * v for v in boot(um)[1:]],
            "todos_os_baus_na_maior_regiao_%": 100 * float(np.mean(okb)) if okb else None, "mapas_com_bau_%": 100 * float(np.mean(com)),
            "cobertura_ERA_celulas_de_100": int((H > 0).sum()), "desvio_densidade": float(np.std(dens)), "desvio_regioes": float(np.std(frag))}


out = {"definicao": "chão = Chão, Baú ou Ponte; vizinhança de 4. ERA: densidade de chão x nº de regiões, grade 10x10. JS em bits (0 = iguais, 1 = disjuntos).", "tamanhos": {}}
rng = np.random.default_rng(1919)
for s in (6, 8):
    cw = []
    while len(cw) < N:
        g, _ = cwfc.wfc(ts, s, s, rng, backtrack=False)
        if g is not None and is_valid(g, ts): cw.append(np.asarray(g))
    sq = []; tent = 0
    while len(sq) < N and tent < 400000:
        lote = amostrador_seq(ts, s, s, rng, 4000); tent += len(lote)
        sq += [np.array(m).reshape(s, s) for m in lote if is_valid(np.array(m).reshape(s, s), ts)]
    sq = sq[:N]
    r = {"CWFC": resumo(cw), "ordem_fixa_validos": resumo(sq), "tentativas_ordem_fixa_ate_completar_400": tent}
    pc, ps = padroes(cw), padroes(sq)
    # referência de ruído de amostragem: JS entre duas metades do CWFC
    r["JS_padroes_2x2_CWFC_vs_ordem_fixa"] = js(pc, ps)
    r["JS_padroes_2x2_CWFC_metade1_vs_metade2"] = js(padroes(cw[:N // 2]), padroes(cw[N // 2:]))
    r["padroes_2x2_distintos"] = {"CWFC": len(pc), "ordem_fixa": len(ps)}
    r["pontos_ERA"] = {"CWFC": [[round(d[0], 4), d[1]] for d in map(desc, cw)], "ordem_fixa": [[round(d[0], 4), d[1]] for d in map(desc, sq)]}
    out["tamanhos"][f"{s}x{s}"] = r
    print(s, "ok", flush=True)
json.dump(out, open("results/exp19_era_jogabilidade.json", "w"), indent=1, ensure_ascii=False)
