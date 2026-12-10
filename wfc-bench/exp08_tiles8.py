"""Exp. 8: tileset de 8 peças (3 qubits por casa). Custo do circuito, simulação com ruído (FakeTorino) e chip real.

    python exp08_tiles8.py estimar          # custo transpilado no FakeTorino e no chip
    python exp08_tiles8.py sim              # simulação ruidosa FakeTorino (results/exp08_sim.json)
    python exp08_tiles8.py submit --backend ibm_kingston
    python exp08_tiles8.py fetch            # (results/exp08.json)
"""
import argparse, json, os, time
import numpy as np
from tiles import TILESETS
from core import exact_target, exact_sequential, map_key
from exp01 import summarize
import qwfc
from exp04_ibm_real import servico, custo

CASOS8 = [("costa8", "2x2"), ("direcional8", "2x2"), ("costa8", "2x3"), ("direcional8", "2x3")]
JOB = "results/exp08_job.json"


def metricas8(tsn, g, counts, extra):
    R, C = map(int, g.split("x")); ts = TILESETS[tsn](); b = qwfc.bits_por_casa(ts.n)
    tgt, qex = exact_target(ts, R, C), exact_sequential(ts, R, C); maps = []
    for bits, c in counts.items(): maps += [map_key(qwfc.bitstring_to_grid(bits.replace(" ", ""), R, C, b))] * c
    r, _ = summarize("QWFC 8 peças", ts, R, C, maps, {}, tgt, qex); r.update(extra); return r


def circs(be):
    from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
    pm = generate_preset_pass_manager(backend=be, optimization_level=3, seed_transpiler=2026)
    return [(t, g, pm.run(qwfc.build_circuit(TILESETS[t](), *map(int, g.split("x"))))) for t, g in CASOS8]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["estimar", "sim", "submit", "fetch"])
    ap.add_argument("--backend", default="ibm_kingston"); ap.add_argument("--shots", type=int, default=1000); a = ap.parse_args()
    os.makedirs("results", exist_ok=True)
    if a.cmd in ("estimar", "sim"):
        from qiskit_ibm_runtime import fake_provider
        be = fake_provider.FakeTorino(); cs = circs(be); out = []
        if a.cmd == "estimar":
            for t, g, q in cs: print(t, g, custo(q))
            return
        from qiskit_aer import AerSimulator
        sim = AerSimulator.from_backend(be, seed_simulator=11 * 100003)
        for t, g, q in cs:
            t0 = time.time(); counts = sim.run(q, shots=a.shots).result().get_counts()
            r = metricas8(t, g, counts, {"backend": "FakeTorino (simulado)", **custo(q)}); out.append(r)
            print(t, g, round(r["taxa_validos"], 3), custo(q), f"{time.time()-t0:.0f}s", flush=True)
        json.dump(out, open("results/exp08_sim.json", "w"), indent=1, ensure_ascii=False); return
    svc = servico()
    if a.cmd == "submit":
        from qiskit_ibm_runtime import SamplerV2
        be = svc.backend(a.backend); cs = circs(be)
        job = SamplerV2(mode=be).run([q for _, _, q in cs], shots=a.shots)
        meta = {"job_id": job.job_id(), "backend": be.name, "shots": a.shots, "casos": [{"tileset": t, "grid": g, **custo(q)} for t, g, q in cs]}
        json.dump(meta, open(JOB, "w"), indent=1); print("enviado", meta["job_id"], [c["portas_2q"] for c in meta["casos"]])
    else:
        meta = json.load(open(JOB)); job = svc.job(meta["job_id"]); print(job.status())
        if "DONE" not in str(job.status()).upper(): return
        res = job.result(); out = []
        for i, c in enumerate(meta["casos"]):
            out.append(metricas8(c["tileset"], c["grid"], res[i].data.c.get_counts(), {"backend": meta["backend"], "job_id": meta["job_id"], **{k: c[k] for k in ("portas_2q", "profundidade")}}))
            print(c["tileset"], c["grid"], round(out[-1]["taxa_validos"], 3))
        json.dump(out, open("results/exp08.json", "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
