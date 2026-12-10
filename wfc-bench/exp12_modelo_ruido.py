"""Exp. 12: modelo simples de ruído. Validade observada = f*v_ideal + (1-f)*v_aleatorio, com f = exp(-eps*G)
(G = portas de 2 qubits; mistura entre a saída ideal do circuito e uma saída uniformemente aleatória).
Ajusta eps por mínimos quadrados em todos os pontos de chip real e avalia o erro."""
import json, numpy as np
from tiles import TILESETS
from core import exact_sequential, is_valid
import itertools
W = "results/"

def v_ideal(ts, R, C):
    d = exact_sequential(ts, R, C); return sum(p for m, p in d.items() if is_valid(np.array(m).reshape(R, C), ts))

def v_rand(ts, R, C):
    r = json.load(open(W + "exp10_baselines.json")); 
    for x in r:
        if x["tileset"] == ts.name and x["grid"] == f"{R}x{C}": return x["fracao_valida_uniforme"]
    # calcula direto por matriz de transferência simples (pequeno)
    n = ts.n; tot = 0
    for g in itertools.product(range(n), repeat=R * C):
        tot += is_valid(np.array(g).reshape(R, C), ts)
    return tot / n ** (R * C)

pts = []  # (chip, tileset, grid, G, v_obs, fonte)
d5 = json.load(open(W + "exp05_job.json"))
# exp05 (Kingston): taxa a partir das contagens
from exp05 import __dict__ as _x  # noqa
c5 = json.load(open(W + "exp05_counts.json"))
import qwfc
for caso in d5["casos"]:
    ts, g = caso["tileset"], caso["grid"]; R, C = map(int, g.split("x"))
    if g in ("3x3", "4x4"):
        cnt = c5["novo"][f"{ts}_{g}"]["counts"]; tot = sum(cnt.values()); ok = 0
        T = TILESETS[ts]()
        for b, k in cnt.items():
            if is_valid(qwfc.bitstring_to_grid(b.replace(" ", ""), R, C), T): ok += k
        pts.append(("ibm_kingston", ts, g, caso["portas_2q"], ok / tot, "exp5"))
E7 = {(r["backend"], r["tileset"], r["grid"]): r for r in json.load(open(W + "exp07.json"))}
G7 = {}
for j in json.load(open(W + "exp07_jobs.json"))["jobs"]:
    for c in j["casos"]: G7[(j["backend"], c["tileset"], c["grid"])] = c["portas_2q"]
for k, r in E7.items(): pts.append((k[0], k[1], k[2], G7[k], r["media"], "exp7"))
for o in json.load(open(W + "exp07b.json")): pts.append(("ibm_kingston", o["tileset"], o["grid"], o["portas_2q"], o["taxa_validos"], "exp7b"))
for ch in ("ibm_marrakesh", "ibm_fez"):
    try:
        for o in json.load(open(W + f"exp07b_{ch}.json")): pts.append((ch, o["tileset"], o["grid"], o["portas_2q"], o["taxa_validos"], "exp7c"))
    except FileNotFoundError: pass
e8 = json.load(open(W + "exp08.json")); gr8 = ["2x2", "2x2", "2x3", "2x3"]
for r, g in zip(e8, gr8): pts.append(("ibm_kingston", r["tileset"], g, r["portas_2q"], r["taxa_validos"], "exp8"))

cache = {}
def ref(ts, g):
    if (ts, g) not in cache:
        T = TILESETS[ts](); R, C = map(int, g.split("x")); cache[(ts, g)] = (v_ideal(T, R, C), v_rand(T, R, C))
    return cache[(ts, g)]
rows = []
for ch, ts, g, G, v, fonte in pts:
    vi, vr = ref(ts, g); f = (v - vr) / (vi - vr) if vi > vr else float("nan")
    rows.append({"chip": ch, "tileset": ts, "grid": g, "G": G, "v_obs": v, "v_ideal": vi, "v_rand": vr, "f_obs": f, "fonte": fonte})
G = np.array([r["G"] for r in rows], float); F = np.array([r["f_obs"] for r in rows])
ok = (F > 0) & np.isfinite(F)
# ajuste de eps minimizando erro quadrático de v (não de f)
def err(eps, sel):
    pred = [np.exp(-eps * r["G"]) * (r["v_ideal"] - r["v_rand"]) + r["v_rand"] for r in np.array(rows)[sel]]
    obs = [r["v_obs"] for r in np.array(rows)[sel]]; return float(np.sum((np.array(pred) - np.array(obs)) ** 2))
grid = np.linspace(1e-4, 5e-3, 4000)
def fit(sel):
    e = grid[int(np.argmin([err(x, sel) for x in grid]))]; return e
out = {"pontos": rows}
sel_all = np.ones(len(rows), bool); out["eps_todos"] = fit(sel_all)
for ch in ("ibm_kingston", "ibm_marrakesh", "ibm_fez"):
    s = np.array([r["chip"] == ch for r in rows])
    if s.sum() > 3: out[f"eps_{ch}"] = fit(s)
eps = out["eps_todos"]
res = [r["v_obs"] - (np.exp(-eps * r["G"]) * (r["v_ideal"] - r["v_rand"]) + r["v_rand"]) for r in rows]
out["rmse"] = float(np.sqrt(np.mean(np.square(res)))); out["mae"] = float(np.mean(np.abs(res)))
out["n"] = len(rows); out["portas_para_f_0.5"] = float(np.log(2) / eps)
json.dump(out, open(W + "exp12_modelo_ruido.json", "w"), indent=1, ensure_ascii=False)
print({k: v for k, v in out.items() if k != "pontos"})


# ---- Modelo 2 (o que usamos no artigo): v = v_ideal * exp(-eps * G), eps por família de regras ----
# ajuste por mínimos quadrados na reta ln(v_ideal/v) = eps*G (pela origem), com peso do tamanho da amostra igual.
def fit_origin(rs):
    x = np.array([r["G"] for r in rs], float); y = np.array([-np.log(r["v_obs"] / r["v_ideal"]) for r in rs if r["v_obs"] > 0])
    x = np.array([r["G"] for r in rs if r["v_obs"] > 0], float)
    e = float((x * y).sum() / (x * x).sum()); yh = e * x
    r2 = 1 - ((y - yh) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return e, float(r2), len(x)
fam = {"costa": lambda r: r["tileset"].startswith("costa"), "direcional": lambda r: r["tileset"].startswith("direcional")}
m2 = {}
for nome, f_ in fam.items():
    rs = [r for r in rows if f_(r)]; e, r2, n = fit_origin(rs)
    pred = [r["v_ideal"] * np.exp(-e * r["G"]) for r in rs]; obs = [r["v_obs"] for r in rs]
    m2[nome] = {"eps": e, "r2_ln": r2, "n": n, "mae_v": float(np.mean(np.abs(np.array(pred) - np.array(obs)))), "portas_para_metade": float(np.log(2) / e)}
    for ch in ("ibm_kingston", "ibm_marrakesh", "ibm_fez"):
        rc = [r for r in rs if r["chip"] == ch]
        if len(rc) >= 4: m2[nome][f"eps_{ch}"] = fit_origin(rc)[0]
out["modelo2"] = m2
for r in rows:
    f_ = "costa" if r["tileset"].startswith("costa") else "direcional"; r["v_modelo2"] = r["v_ideal"] * float(np.exp(-m2[f_]["eps"] * r["G"]))
json.dump(out, open(W + "exp12_modelo_ruido.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(m2, indent=1))
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(6.2, 3.2)); cols = {"costa": "#2B6CB0", "direcional": "#D9622B"}
for nome in fam:
    rs = [r for r in rows if fam[nome](r) and r["v_obs"] > 0]
    ax.scatter([r["G"] for r in rs], [r["v_obs"] / r["v_ideal"] for r in rs], s=14, alpha=.7, color=cols[nome], label=f"{nome} (dados)")
    xs = np.linspace(100, 2600, 200); ax.plot(xs, np.exp(-m2[nome]["eps"] * xs), color=cols[nome], lw=1.2, label=f"{nome}: exp(−{m2[nome]['eps']*1000:.1f}·10⁻³·G)")
ax.set_yscale("log"); ax.set_xlabel("portas de 2 qubits (G)"); ax.set_ylabel("válidos reais / válidos ideais"); ax.legend(fontsize=7)
ax.spines[["top", "right"]].set_visible(False); fig.tight_layout(); fig.savefig(W + "fig_modelo_ruido.png", dpi=220)
