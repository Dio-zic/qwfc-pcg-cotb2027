"""Exp. 16b: supressão de erro do Sampler V2 (dynamical decoupling e Pauli twirling de portas) no Kingston.

Os mesmos 4 circuitos da semente 2026 (2x2 e 2x3, costa e direcional), 1024 medições cada, em 3 jobs:
só DD, só twirling de portas (32 randomizações x 32 medições) e os dois juntos.
python exp16b_supressao_erro.py submit | fetch
"""
import json, sys
import numpy as np
from tiles import TILESETS
from core import is_valid
import qwfc
from exp04_ibm_real import servico, custo, CASOS

JOB = "results/exp16b_jobs.json"; OUT = "results/exp16b_chip.json"; BACKEND = "ibm_kingston"
MODOS = {"dd": dict(dd=True, tw=False), "twirling": dict(dd=False, tw=True), "dd+twirling": dict(dd=True, tw=True)}

if __name__ == "__main__":
    svc = servico(); be = svc.backend(BACKEND)
    if sys.argv[1] == "submit":
        from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
        from qiskit_ibm_runtime import SamplerV2
        pm = generate_preset_pass_manager(backend=be, optimization_level=3, seed_transpiler=2026)
        pubs = [pm.run(qwfc.build_circuit(TILESETS[t](), *map(int, g.split("x")))) for t, g in CASOS]; jobs = {}
        for nome, m in MODOS.items():
            s = SamplerV2(mode=be)
            if m["dd"]: s.options.dynamical_decoupling.enable = True
            if m["tw"]:
                s.options.twirling.enable_gates = True; s.options.twirling.num_randomizations = 32; s.options.twirling.shots_per_randomization = 32
            job = s.run(pubs, shots=1024); jobs[nome] = job.job_id(); print(nome, job.job_id())
        json.dump({"backend": BACKEND, "jobs": jobs, "casos": CASOS}, open(JOB, "w"), indent=1)
    else:
        M = json.load(open(JOB)); out = []
        for nome, jid in M["jobs"].items():
            job = svc.job(jid); print(nome, job.status())
            if "DONE" not in str(job.status()).upper(): sys.exit()
            res = job.result()
            for i, (t, g) in enumerate(CASOS):
                R, C = map(int, g.split("x")); ts = TILESETS[t](); cnt = res[i].data.c.get_counts()
                ok = sum(c * is_valid(qwfc.bitstring_to_grid(b.replace(" ", ""), R, C), ts) for b, c in cnt.items()); tot = sum(cnt.values())
                out.append({"modo": nome, "tileset": t, "grid": g, "medicoes": tot, "taxa_validos": ok / tot})
        json.dump(out, open(OUT, "w"), indent=1)
        for r in out: print(r["modo"], r["tileset"], r["grid"], round(r["taxa_validos"], 3))
