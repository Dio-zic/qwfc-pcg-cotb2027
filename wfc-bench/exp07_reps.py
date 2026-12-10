"""Exp. 7: repetições dos 4 circuitos pequenos (2x2/2x3) em vários chips IBM reais, para ter margem de erro entre jobs.

    python exp07_reps.py submit --backend ibm_fez --reps 8
    python exp07_reps.py fetch      # baixa contagens dos jobs concluídos (results/exp07_counts.json)
    python exp07_reps.py analisar   # média, IC95 (t de Student) por chip e total (results/exp07.json)
Credenciais só por variável de ambiente.
"""
import argparse, json, os, time
import numpy as np
from scipy import stats
from exp04_ibm_real import servico, circuitos, custo, CASOS, metricas

JOBS, COUNTS = "results/exp07_jobs.json", "results/exp07_counts.json"


def carregar(p, padrao):
    return json.load(open(p)) if os.path.exists(p) else padrao


def submit(a):
    from qiskit_ibm_runtime import SamplerV2
    be = servico().backend(a.backend); circs = circuitos(be)
    meta = [{"tileset": t, "grid": g, **custo(q)} for t, g, q in circs]
    D = carregar(JOBS, {"jobs": []})
    for r in range(a.reps):
        try:
            job = SamplerV2(mode=be).run([q for _, _, q in circs], shots=a.shots)
        except Exception as e:
            print("falha no envio", r, type(e).__name__, str(e)[:200]); break
        D["jobs"].append({"job_id": job.job_id(), "backend": be.name, "shots": a.shots, "casos": meta, "enviado_em": time.strftime("%Y-%m-%d %H:%M:%S")})
        json.dump(D, open(JOBS, "w"), indent=1); print("enviado", be.name, job.job_id())


def fetch(a):
    svc = servico(); D = carregar(JOBS, {"jobs": []}); C = carregar(COUNTS, {})
    for j in D["jobs"]:
        if j["job_id"] in C: continue
        job = svc.job(j["job_id"]); st = str(job.status())
        if "DONE" not in st.upper(): print(j["job_id"], j["backend"], st); continue
        res = job.result(); m = job.metrics().get("timestamps", {})
        C[j["job_id"]] = {"backend": j["backend"], "fim": m.get("finished"), "counts": [res[i].data.c.get_counts() for i in range(len(j["casos"]))]}
    json.dump(C, open(COUNTS, "w")); print("jobs com contagens:", len(C), "de", len(D["jobs"]))


def analisar(a):
    D = carregar(JOBS, {"jobs": []}); C = carregar(COUNTS, {}); linhas = []
    por = {}
    for j in D["jobs"]:
        if j["job_id"] not in C: continue
        for i, c in enumerate(j["casos"]):
            r = metricas(c["tileset"], c["grid"], C[j["job_id"]]["counts"][i], {})
            por.setdefault((j["backend"], c["tileset"], c["grid"]), []).append(r["taxa_validos"])
    for (be, t, g), v in sorted(por.items()):
        v = np.array(v); n = len(v)
        h = stats.t.ppf(0.975, n - 1) * v.std(ddof=1) / np.sqrt(n) if n > 1 else float("nan")
        linhas.append({"backend": be, "tileset": t, "grid": g, "jobs": n, "media": float(v.mean()), "ic95_meia": float(h), "dp": float(v.std(ddof=1)) if n > 1 else float("nan"),
                       "min": float(v.min()), "max": float(v.max()), "taxas": [float(x) for x in v]})
    json.dump(linhas, open("results/exp07.json", "w"), indent=1)
    for r in linhas: print(r["backend"], r["tileset"], r["grid"], r["jobs"], round(r["media"], 3), "±", round(r["ic95_meia"], 3), "dp", round(r["dp"], 3))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["submit", "fetch", "analisar"])
    ap.add_argument("--backend", default="ibm_kingston"); ap.add_argument("--reps", type=int, default=8); ap.add_argument("--shots", type=int, default=1000)
    a = ap.parse_args(); os.makedirs("results", exist_ok=True); {"submit": submit, "fetch": fetch, "analisar": analisar}[a.cmd](a)
