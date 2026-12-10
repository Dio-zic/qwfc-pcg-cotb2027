"""Experimento 3: repetições com várias sementes e margens de erro.

Repete, para cada (tileset, grid, método), N rodadas independentes (sementes diferentes) e relata média e
intervalo de confiança de 95% (t de Student sobre as rodadas) para:
  - taxa_validos
  - tvd_alvo   (TVD entre os mapas válidos gerados e a distribuição-alvo exata)
  - tvd_era    (TVD do histograma de expressive range contra o alvo)
Métodos: CWFC sequencial / restart / backtracking, QWFC ideal, QWFC com ruído de FakeTorino e FakeSherbrooke.
O circuito é transpilado uma vez por (backend, tileset, grid) com semente fixa; o que varia entre rodadas é
a amostragem (semente do simulador e do gerador clássico).

Uso: python exp03.py [--rodadas-ideal 10] [--rodadas-ruido 5] [--workers 4]
"""
import argparse, csv, json, math, time
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np


def _task(spec):
    from qiskit import transpile
    from qiskit_aer import AerSimulator
    from qiskit_ibm_runtime import fake_provider
    from tiles import TILESETS
    from core import exact_target, exact_sequential, map_key
    from exp01 import summarize
    import cwfc, qwfc

    tsname, g, method, seed, n = spec
    R, C = map(int, g.split("x"))
    ts = TILESETS[tsname]()
    target = exact_target(ts, R, C)
    qexact = exact_sequential(ts, R, C)
    t0 = time.perf_counter()
    if method.startswith("CWFC"):
        rng = np.random.default_rng(seed)
        maps = []
        for _ in range(n):
            if method == "CWFC sequencial":
                m, _i = cwfc.sequential(ts, R, C, rng)
            else:
                m, _i = cwfc.wfc(ts, R, C, rng, backtrack=(method == "CWFC backtracking"))
            if m is not None:
                maps.append(map_key(m))
    else:
        qc = qwfc.build_circuit(ts, R, C)
        if method == "QWFC ideal":
            sim = AerSimulator(seed_simulator=seed, max_parallel_threads=1)
            tqc = transpile(qc, sim)
        else:
            bname = method.split()[1]
            backend = getattr(fake_provider, "Fake" + bname)()
            # O Aer semeia cada shot com (semente + índice do shot): sementes vizinhas repetem quase os mesmos
            # shots. Por isso as sementes do simulador ruidoso ficam bem separadas (>> número de shots).
            sim = AerSimulator.from_backend(backend, seed_simulator=seed * 100003, max_parallel_threads=1)
            tqc = transpile(qc, backend=backend, optimization_level=3, seed_transpiler=2026)
        counts = sim.run(tqc, shots=n).result().get_counts()
        maps = []
        for bits, c in counts.items():
            maps += [map_key(qwfc.bitstring_to_grid(bits.replace(" ", ""), R, C))] * c
    r, valid = summarize(method, ts, R, C, maps, {}, target, qexact)
    return {"tileset": tsname, "grid": g, "metodo": method, "semente": seed, "amostras": n,
            "taxa_validos": r["taxa_validos"], "tvd_alvo": r["tvd_alvo"], "tvd_era": r["tvd_era_alvo"],
            "cobertura": r["cobertura"], "segundos": time.perf_counter() - t0}


def ic95(x):
    x = np.asarray([v for v in x if not (v is None or math.isnan(v))], float)
    if len(x) == 0:
        return float("nan"), float("nan")
    if len(x) == 1:
        return float(x[0]), float("nan")
    from scipy import stats
    h = stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / math.sqrt(len(x))
    return float(x.mean()), float(h)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rodadas-ideal", type=int, default=10)
    ap.add_argument("--rodadas-ruido", type=int, default=5)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--tilesets", nargs="+", default=["costa", "direcional"])
    ap.add_argument("--grids", nargs="+", default=["2x2", "2x3", "3x3"])
    ap.add_argument("--out", default="results")
    a = ap.parse_args()

    NOISY_SHOTS = {"2x2": 1000, "2x3": 1000, "3x3": 300}
    specs = []
    for ts in a.tilesets:
        for g in a.grids:
            for m in ["CWFC sequencial", "CWFC restart", "CWFC backtracking", "QWFC ideal"]:
                specs += [(ts, g, m, 1000 + s, 2000) for s in range(a.rodadas_ideal)]
            for m in ["QWFC Torino", "QWFC Sherbrooke"]:
                specs += [(ts, g, m, 2000 + s, NOISY_SHOTS[g]) for s in range(a.rodadas_ruido)]
    # tarefas pesadas primeiro, para equilibrar a carga
    specs.sort(key=lambda s: -(s[4] * (1 if s[2].startswith("QWFC ") and s[2] != "QWFC ideal" else 0.01)
                               * (int(s[1][0]) * int(s[1][2]))))
    # grava cada rodada assim que termina e retoma de onde parou se o processo for interrompido
    import os
    jl = f"{a.out}/exp03_rodadas.jsonl"
    rows = [json.loads(l) for l in open(jl)] if os.path.exists(jl) else []
    done = {(r["tileset"], r["grid"], r["metodo"], r["semente"]) for r in rows}
    specs = [s for s in specs if (s[0], s[1], s[2], s[3]) not in done]
    print(f"{len(rows)} rodadas já feitas, {len(specs)} a fazer", flush=True)
    t0 = time.time()
    with ProcessPoolExecutor(a.workers) as ex:
        futs = [ex.submit(_task, s) for s in specs]
        for k, f in enumerate(as_completed(futs), 1):
            r = f.result(); rows.append(r)
            with open(jl, "a") as fh:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            print(f"[{k}/{len(specs)} {time.time()-t0:.0f}s] {r['tileset']} {r['grid']} {r['metodo']} s={r['semente']} "
                  f"validos={r['taxa_validos']:.3f}", flush=True)
    json.dump(rows, open(f"{a.out}/exp03_rodadas.json", "w"), indent=1, ensure_ascii=False)

    agg = []
    keys = sorted({(r["tileset"], r["grid"], r["metodo"]) for r in rows})
    for ts, g, m in keys:
        rr = [r for r in rows if (r["tileset"], r["grid"], r["metodo"]) == (ts, g, m)]
        row = {"tileset": ts, "grid": g, "metodo": m, "rodadas": len(rr), "amostras_por_rodada": rr[0]["amostras"]}
        for k in ["taxa_validos", "tvd_alvo", "tvd_era", "cobertura"]:
            mu, h = ic95([r[k] for r in rr]); row[k] = mu; row[k + "_ic95"] = h
        agg.append(row)
    with open(f"{a.out}/exp03.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(agg[0])); w.writeheader(); w.writerows(agg)
    print("ok", f"{time.time()-t0:.0f}s")
