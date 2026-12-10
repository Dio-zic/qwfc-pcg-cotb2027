"""Exp. 18: circuito QWFC podado nas combinações de vizinhos que nunca ocorrem (distribuição ideal idêntica) no ibm_kingston.

Original e podado no MESMO job, para 3 sementes de transpilação, grids 2x2, 2x3 e 3x3, costa e direcional, 1000 medições cada.
Testa se cortar portas de 2 qubits (sem mudar o resultado ideal) sobe a validade como o modelo exp(-eps*G) prevê.
python exp18_poda_estados_impossiveis.py submit | fetch
"""
import json, sys, math
import numpy as np
from tiles import TILESETS
from core import is_valid
import qwfc
from exp04_ibm_real import servico, custo
from exp16_lib import build_circuit_sem_estados_impossiveis

JOB = "results/exp18_job.json"; OUT = "results/exp18_chip.json"; BACKEND = "ibm_kingston"; SEEDS = [2026, 1, 2]
GRIDS = ["2x2", "2x3", "3x3"]

if __name__ == "__main__":
    svc = servico(); be = svc.backend(BACKEND)
    if sys.argv[1] == "submit":
        from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
        from qiskit_ibm_runtime import SamplerV2
        pubs, meta = [], []
        for sd in SEEDS:
            pm = generate_preset_pass_manager(backend=be, optimization_level=3, seed_transpiler=sd)
            for t in ("costa", "direcional"):
                for g in GRIDS:
                    R, C = map(int, g.split("x")); ts = TILESETS[t]()
                    for versao, qc in (("original", qwfc.build_circuit(ts, R, C)), ("podado", build_circuit_sem_estados_impossiveis(ts, R, C))):
                        q = pm.run(qc); pubs.append(q); meta.append({"semente": sd, "tileset": t, "grid": g, "versao": versao, **custo(q)})
        job = SamplerV2(mode=be).run(pubs, shots=1000)
        json.dump({"job_id": job.job_id(), "backend": BACKEND, "casos": meta}, open(JOB, "w"), indent=1); print(len(pubs), "circuitos; enviado", job.job_id())
    else:
        M = json.load(open(JOB)); job = svc.job(M["job_id"]); print(job.status())
        if "DONE" not in str(job.status()).upper(): sys.exit()
        res = job.result(); out = []
        for i, c in enumerate(M["casos"]):
            R, C = map(int, c["grid"].split("x")); ts = TILESETS[c["tileset"]](); cnt = res[i].data.c.get_counts()
            ok = sum(n * is_valid(qwfc.bitstring_to_grid(b.replace(" ", ""), R, C), ts) for b, n in cnt.items()); tot = sum(cnt.values())
            out.append({**c, "taxa_validos": ok / tot})
        json.dump(out, open(OUT, "w"), indent=1); print("ok", len(out))
