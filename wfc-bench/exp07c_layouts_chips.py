"""Exp. 7c: mesma lógica, mas com 6 sementes de transpilação (layouts diferentes) no mesmo job e no mesmo chip.
Separa o efeito do layout (escolha dos qubits físicos) do efeito do dia/calibração.
    python exp07b_layouts.py submit --backend ibm_kingston ; fetch ; (imprime o resumo)"""
import argparse, json, os
import numpy as np
from tiles import TILESETS
import qwfc
from exp04_ibm_real import servico, custo, CASOS, metricas
JOB = "results/exp07b_job_"+os.environ["CHIP"]+".json"; SEEDS = [1, 2, 3, 4, 5, 6]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["submit", "fetch"]); ap.add_argument("--backend", default="ibm_kingston"); a = ap.parse_args()
    svc = servico()
    if a.cmd == "submit":
        from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
        from qiskit_ibm_runtime import SamplerV2
        be = svc.backend(a.backend); pubs, meta = [], []
        for sd in SEEDS:
            pm = generate_preset_pass_manager(backend=be, optimization_level=3, seed_transpiler=sd)
            for t, g in CASOS:
                q = pm.run(qwfc.build_circuit(TILESETS[t](), *map(int, g.split("x"))))
                lay = sorted({q.find_bit(i.qubits[0]).index for i in q.data if i.operation.name == "measure"})
                meta.append({"semente": sd, "tileset": t, "grid": g, "qubits_fisicos": lay, **custo(q)}); pubs.append(q)
        job = SamplerV2(mode=be).run(pubs, shots=1000)
        json.dump({"job_id": job.job_id(), "backend": be.name, "casos": meta}, open(JOB, "w"), indent=1); print("enviado", job.job_id())
    else:
        M = json.load(open(JOB)); job = svc.job(M["job_id"]); print(job.status())
        if "DONE" not in str(job.status()).upper(): return
        res = job.result(); out = []
        for i, c in enumerate(M["casos"]):
            r = metricas(c["tileset"], c["grid"], res[i].data.c.get_counts(), {}); out.append({**c, "taxa_validos": r["taxa_validos"]})
        json.dump(out, open("results/exp07b_"+os.environ["CHIP"]+".json", "w"), indent=1)
        for t, g in CASOS:
            v = [(o["portas_2q"], round(o["taxa_validos"], 3)) for o in out if o["tileset"] == t and o["grid"] == g]; print(t, g, v)


main()
