"""Exp. 16: novos testes no chip IBM real (Kingston), um job com 38 circuitos de 1000 medições.

A  efeito do layout: 6 sementes de transpilação mais a semente 2026, todas no MESMO job (sem efeito de dia);
B  dose-resposta do número de portas: acrescenta pares de portas CZ que se anulam (separados por barreiras)
   e compara a queda de validade com a prevista por exp(-eps * portas extras);
C  código de bits das peças (costa): melhor e pior código contra o padrão, mesmo circuito e mesmas portas.

python exp16_novos_testes_chip.py submit | fetch
"""
import json, sys
import numpy as np
from qiskit import QuantumCircuit
from tiles import TILESETS
from core import is_valid
import qwfc
from exp04_ibm_real import servico, custo, CASOS
from exp16_lib import permuta

JOB = "results/exp16_job.json"; OUT = "results/exp16_chip.json"
BACKEND = "ibm_kingston"; SEEDS = [1, 2, 3, 4, 5, 6, 2026]; K_PARES = [25, 50, 100]
COD_MELHOR = (2, 3, 1, 0); COD_PIOR = (0, 3, 2, 1)


def com_pares_extras(tqc, k):
    """Acrescenta k pares de CZ idênticos (barreira entre eles) num par de qubits já acoplado, antes das medições."""
    par = next(tuple(tqc.find_bit(q).index for q in i.qubits) for i in tqc.data if len(i.qubits) == 2 and i.operation.name in ("cz", "cx", "ecr"))
    novo = tqc.copy_empty_like(); feito = False
    for i in tqc.data:
        if i.operation.name == "measure" and not feito:
            for _ in range(k):
                novo.cz(*par); novo.barrier(*par); novo.cz(*par); novo.barrier(*par)
            feito = True
        novo.append(i.operation, i.qubits, i.clbits)
    return novo


def circuitos(be):
    from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
    pubs, meta = [], []
    pms = {sd: generate_preset_pass_manager(backend=be, optimization_level=3, seed_transpiler=sd) for sd in SEEDS}
    for sd in SEEDS:
        for t, g in CASOS:
            q = pms[sd].run(qwfc.build_circuit(TILESETS[t](), *map(int, g.split("x"))))
            meta.append({"parte": "A", "semente": sd, "tileset": t, "grid": g, "cod": [0, 1, 2, 3], "extra": 0, **custo(q)}); pubs.append(q)
    for t in ("costa", "direcional"):
        base = pms[2026].run(qwfc.build_circuit(TILESETS[t](), 2, 2))
        for k in K_PARES:
            q = com_pares_extras(base, k)
            meta.append({"parte": "B", "semente": 2026, "tileset": t, "grid": "2x2", "cod": [0, 1, 2, 3], "extra": 2 * k, "portas_2q": custo(base)["portas_2q"] + 2 * k}); pubs.append(q)
    for nome, cod in (("melhor", COD_MELHOR), ("pior", COD_PIOR)):
        for g in ("2x2", "2x3"):
            ts = permuta(TILESETS["costa"](), cod)
            q = pms[2026].run(qwfc.build_circuit(ts, *map(int, g.split("x"))))
            meta.append({"parte": "C_" + nome, "semente": 2026, "tileset": "costa", "grid": g, "cod": list(cod), "extra": 0, **custo(q)}); pubs.append(q)
    return pubs, meta


def taxa(meta, counts):
    R, C = map(int, meta["grid"].split("x")); ts = permuta(TILESETS[meta["tileset"]](), meta["cod"])
    ok = tot = 0
    for b, c in counts.items():
        ok += c * is_valid(qwfc.bitstring_to_grid(b.replace(" ", ""), R, C), ts); tot += c
    return ok / tot


if __name__ == "__main__":
    svc = servico(); be = svc.backend(BACKEND)
    if sys.argv[1] == "submit":
        from qiskit_ibm_runtime import SamplerV2
        pubs, meta = circuitos(be); print(len(pubs), "circuitos")
        job = SamplerV2(mode=be).run(pubs, shots=1000)
        json.dump({"job_id": job.job_id(), "backend": BACKEND, "casos": meta}, open(JOB, "w"), indent=1); print("enviado", job.job_id())
    else:
        M = json.load(open(JOB)); job = svc.job(M["job_id"]); print(job.status())
        if "DONE" not in str(job.status()).upper(): sys.exit()
        res = job.result(); out = []
        for i, c in enumerate(M["casos"]):
            out.append({**c, "taxa_validos": taxa(c, res[i].data.c.get_counts())})
        json.dump(out, open(OUT, "w"), indent=1)
        try: print("segundos de chip:", job.usage())
        except Exception as e: print("uso:", e)
