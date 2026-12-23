"""Compara a ordem fixa do C# (Unity) com a distribuição exata calculada em Python, S=3.
python3 compara.py saida_Vale.txt saida_Montanha.txt"""
import sys, json, collections, numpy as np
S, N = 3, 13

def exata(allow, dom, w):
    dist = {(): 1.0}
    for k in range(S * S):
        z, x = divmod(k, S); novo = {}
        for pref, p in dist.items():
            a = dom[k]
            if x > 0: a &= allow[pref[k - 1]]
            if z > 0: a &= allow[pref[k - S]]
            if a == 0: a = dom[k]
            ts = [t for t in range(N) if a >> t & 1]; ws = np.array([w[k * N + t] for t in ts], float); ws /= ws.sum()
            for t, q in zip(ts, ws): novo[pref + (t,)] = novo.get(pref + (t,), 0.0) + p * q
        dist = novo
    return dist

res = {}
for f in sys.argv[1:]:
    L = open(f).read().split("\n")
    allow = list(map(int, L[0].split()[1:])); dom = list(map(int, L[1].split()[1:])); w = list(map(float, L[2].split()[1:]))
    amostras = [tuple(map(int, l.split()[1].split(","))) for l in L[3:] if l.startswith("S ")]
    n = len(amostras); emp = collections.Counter(amostras); ex = exata(allow, dom, w)
    tvd = 0.5 * sum(abs(emp.get(k, 0) / n - ex.get(k, 0)) for k in set(emp) | set(ex))
    # TVD esperada só por ruído de amostragem: simula n amostras da distribuição exata
    rng = np.random.default_rng(3); keys = list(ex); p = np.array([ex[k] for k in keys]); p /= p.sum()
    c = rng.multinomial(n, p); tvd_ref = 0.5 * float(np.abs(c / n - p).sum())
    fora = sum(v for k, v in emp.items() if k not in ex)
    res[f] = {"amostras_C#": n, "mapas_distintos_exatos": len(ex), "mapas_distintos_C#": len(emp), "TVD_C#_vs_exata": round(tvd, 5),
              "TVD_so_por_ruido_de_amostragem": round(tvd_ref, 5), "amostras_C#_fora_do_suporte_exato": fora}
    print(f, json.dumps(res[f], ensure_ascii=False))
json.dump(res, open("resultado_equivalencia.json", "w"), indent=1, ensure_ascii=False)
