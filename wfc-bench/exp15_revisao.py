"""Exp. 15: revisão dos números do artigo (a pedido do orientador).

Cinco verificações, todas a partir dos dados brutos em results/:
  A  amplitude do efeito do layout, separando quais execuções são comparadas;
  B  validação do modelo de ruído sem usar os pontos 3x3 e 4x4 no ajuste, e comparação entre
     G medido (circuito transpilado) e G extrapolado (lei de potência);
  C  incerteza do HWFC condicionado quando as 100 medições por contexto são reaproveitadas
     (bootstrap por contexto) contra o intervalo binomial ingênuo de 1000 mapas independentes;
  D  limites inferiores (Wilson) para os "100% de mapas válidos" do CWFC;
  E  jogabilidade dos mapas do dungeon8: conectividade, caminhos e acesso aos baús.

python exp15_revisao.py        -> grava results/exp15_revisao.json
"""
import json, math, collections
import numpy as np
from tiles import TILESETS
from core import is_valid, NONE
from exp05 import amostrador_seq
import cwfc, qwfc

W = "results/"
out = {}


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d


# ---------------------------------------------------------------- A: layout
layout = {}
fontes = {"ibm_kingston": "exp07b.json", "ibm_fez": "exp07b_ibm_fez.json", "ibm_marrakesh": "exp07b_ibm_marrakesh.json"}
for chip, arq in fontes.items():
    g = collections.defaultdict(list)
    for r in json.load(open(W + arq)):
        g[f"{r['tileset']} {r['grid']}"].append(r["taxa_validos"])
    layout[chip] = {k: {"layouts": len(v), "min": min(v), "max": max(v), "amplitude_pp": 100 * (max(v) - min(v))} for k, v in g.items()}
e7 = {(r["backend"], r["tileset"], r["grid"]): r for r in json.load(open(W + "exp07.json"))}
k7 = e7[("ibm_kingston", "direcional", "2x3")]
b = layout["ibm_kingston"]["direcional 2x3"]
layout["caso_do_artigo"] = {
    "caso": "Kingston, direcional 2x3",
    "seis_layouts_mesmo_job": {"min": b["min"], "max": b["max"], "amplitude_pp": b["amplitude_pp"]},
    "layout_tabela_media_8_jobs": k7["media"],
    "amplitude_incluindo_layout_da_tabela_pp": 100 * (k7["media"] - b["min"]),
    "obs": "os 14,8 pp misturam 6 layouts de um mesmo job com a média de 8 jobs de outro dia; a comparação limpa entre layouts é a de 7,4 pp.",
}
ampl = [v["amplitude_pp"] for chip in fontes for v in layout[chip].values()]
layout["resumo_pp"] = {"kingston_max": max(v["amplitude_pp"] for v in layout["ibm_kingston"].values()),
                       "todos_chips_max": max(ampl), "mediana": float(np.median(ampl))}
out["A_layout"] = layout

# ---------------------------------------------------------------- B: modelo de ruído
M = json.load(open(W + "exp12_modelo_ruido.json")); P = M["pontos"]
fam = lambda t: "costa" if t.startswith("costa") else "direcional"


def eps_origem(rs):
    rs = [r for r in rs if r["v_obs"] > 0]
    x = np.array([r["G"] for r in rs], float); y = np.array([-math.log(r["v_obs"] / r["v_ideal"]) for r in rs])
    return float((x * y).sum() / (x * x).sum()), len(rs)


GFIT = {4: (16.4, 1.6), 8: (70.0, 2.0)}
modelo = {"n_pontos_total": len(P), "familias": {}}
for f in ("costa", "direcional"):
    treino = [r for r in P if fam(r["tileset"]) == f and r["grid"] in ("2x2", "2x3")]
    eps, n = eps_origem(treino)
    teste = [r for r in P if fam(r["tileset"]) == f and r["grid"] in ("3x3", "4x4")]
    todos = [r for r in P if fam(r["tileset"]) == f]
    eps_todos, n_todos = eps_origem(todos)
    linhas = []
    for r in teste:
        N = int(r["grid"][0]) ** 2; a, bb = GFIT[4]; Gx = a * N ** bb
        linhas.append({"chip": r["chip"], "grid": r["grid"], "G_medido": r["G"], "G_extrapolado": Gx,
                       "v_obs": r["v_obs"], "v_ideal": r["v_ideal"],
                       "prev_ajuste_so_2x2_2x3_G_medido": r["v_ideal"] * math.exp(-eps * r["G"]),
                       "prev_ajuste_so_2x2_2x3_G_extrapolado": r["v_ideal"] * math.exp(-eps * Gx),
                       "prev_ajuste_com_todos_G_medido (artigo)": r["v_ideal"] * math.exp(-eps_todos * r["G"])})
    modelo["familias"][f] = {"eps_treino_2x2_2x3": eps, "n_treino": n, "eps_todos_os_pontos": eps_todos, "n_todos": n_todos, "teste_3x3_4x4": linhas}
out["B_modelo"] = modelo

# ---------------------------------------------------------------- C: HWFC com reuso
C = json.load(open(W + "exp11_counts.json")); hw = {}
rng = np.random.default_rng(15)


def decodifica(contagens):
    d = {}
    for ks, cnt in contagens.items():
        k = json.loads(ks); k = (tuple(k[0]), tuple(k[1])); d[k] = [b for b, c in cnt.items() for _ in range(c)]
    return d


def montar(ts, dados, rng, n):
    ok_n = 0
    for _ in range(n):
        G = np.full((4, 4), -1); ok = True
        for bi in range(2):
            for bj in range(2):
                L = (int(G[2 * bi, 2 * bj - 1]), int(G[2 * bi + 1, 2 * bj - 1])) if bj else (NONE, NONE)
                T = (int(G[2 * bi - 1, 2 * bj]), int(G[2 * bi - 1, 2 * bj + 1])) if bi else (NONE, NONE)
                am = dados.get((L, T))
                if not am: ok = False; break
                G[2 * bi:2 * bi + 2, 2 * bj:2 * bj + 2] = qwfc.bitstring_to_grid(am[rng.integers(len(am))].replace(" ", ""), 2, 2)
        ok_n += bool(ok and is_valid(G, ts))
    return ok_n / n


for tsn in ("costa", "direcional"):
    ts = TILESETS[tsn](); dados = decodifica(C[tsn])
    ponto = montar(ts, dados, rng, 1000)
    reps = []
    for _ in range(100):  # bootstrap: reamostra as 100 medições de cada contexto, remonta 1000 mapas
        nd = {k: [v[i] for i in rng.integers(len(v), size=len(v))] for k, v in dados.items()}
        reps.append(montar(ts, nd, rng, 1000))
    lo_b, hi_b = wilson(round(ponto * 1000), 1000)
    hw[tsn] = {"validos_1000_mapas": ponto, "ic95_binomial_ingenuo": [lo_b, hi_b],
               "ic95_bootstrap_por_contexto": [float(np.percentile(reps, 2.5)), float(np.percentile(reps, 97.5))],
               "dp_bootstrap": float(np.std(reps)), "medicoes_fisicas_distintas": 289 * 100, "circuitos": 289, "shots_por_circuito": 100}
out["C_hwfc_reuso"] = hw

# ---------------------------------------------------------------- D: 100% válidos
d13 = json.load(open(W + "exp13_grids_maiores.json")); dl = []
for r in d13:
    n = 300 if int(r["grid"].split("x")[0]) <= 6 else 100
    k = round(r["valid_cwfc"] * n); lo, _ = wilson(k, n)
    dl.append({"tileset": r["tileset"], "grid": r["grid"], "mapas": n, "validos": k, "limite_inferior_95": lo})
out["D_cwfc_100pct"] = {"exp13": dl, "regra_dos_tres": "com n mapas válidos e 0 inválidos, o limite inferior de 95% é aproximadamente 1 - 3/n"}

# ---------------------------------------------------------------- E: jogabilidade (dungeon8)
ts = TILESETS["dungeon8"](); NM = list(ts.names); WALK = {NM.index("Chão"), NM.index("Baú"), NM.index("Ponte")}; BAU = NM.index("Baú")


def componentes(g):
    R, Cc = g.shape; vis = np.zeros_like(g, bool); comps = []
    for i in range(R):
        for j in range(Cc):
            if g[i, j] in WALK and not vis[i, j]:
                st = [(i, j)]; vis[i, j] = True; cel = []
                while st:
                    a, b_ = st.pop(); cel.append((a, b_))
                    for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        x, y = a + da, b_ + db
                        if 0 <= x < R and 0 <= y < Cc and g[x, y] in WALK and not vis[x, y]: vis[x, y] = True; st.append((x, y))
                comps.append(cel)
    return comps


def metricas(maps):
    n = len(maps); m = collections.Counter(); frac = []
    for g in maps:
        cs = componentes(g); cel = sum(len(c) for c in cs)
        if not cs: m["sem_chao"] += 1; continue
        maior = max(cs, key=len); frac.append(len(maior) / cel)
        m["uma_regiao"] += len(cs) == 1
        baus = [(i, j) for i in range(g.shape[0]) for j in range(g.shape[1]) if g[i, j] == BAU]
        m["com_bau"] += bool(baus)
        if baus:
            sm = set(maior); m["todos_baus_acessiveis"] += all(b_ in sm for b_ in baus)
        m["ponte_ligando"] += False
    return {"mapas": n, "sem_chao_%": 100 * m["sem_chao"] / n, "uma_unica_regiao_%": 100 * m["uma_regiao"] / n,
            "fracao_do_chao_na_maior_regiao_media": float(np.mean(frac)) if frac else 0.0,
            "com_algum_bau_%": 100 * m["com_bau"] / n,
            "todos_os_baus_na_maior_regiao_%_dos_mapas_com_bau": (100 * m["todos_baus_acessiveis"] / m["com_bau"]) if m["com_bau"] else None}


jog = {}
rng = np.random.default_rng(1515)
for s in (6, 10):
    cw = []
    while len(cw) < 300:
        g, _ = cwfc.wfc(ts, s, s, rng, backtrack=False)
        if g is not None and is_valid(g, ts): cw.append(np.asarray(g))
    sq = [np.array(m).reshape(s, s) for m in amostrador_seq(ts, s, s, rng, 6000)]
    sq = [g for g in sq if is_valid(g, ts)][:300]
    jog[f"{s}x{s}"] = {"CWFC": metricas(cw), "ordem_fixa_so_validos": metricas(sq) if sq else None, "n_ordem_fixa_validos": len(sq)}
out["E_jogabilidade_dungeon8"] = {"definicao": "chão = Chão, Baú ou Ponte; vizinhança de 4; Água, Lava, Rocha, Parede e Minério bloqueiam; região = componente conexo do chão", "resultados": jog}

json.dump(out, open(W + "exp15_revisao.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps({k: v for k, v in out.items() if k in ("A_layout",)}, ensure_ascii=False, indent=1)[:2500])
print(json.dumps(out["B_modelo"], ensure_ascii=False, indent=1)[:3500])
print(json.dumps(out["C_hwfc_reuso"], ensure_ascii=False, indent=1))
print(json.dumps(out["E_jogabilidade_dungeon8"], ensure_ascii=False, indent=1))
