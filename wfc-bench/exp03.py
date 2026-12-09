# Experimento 3: novos testes em chip IBM.
#  A) circuito podado x original (2x2, 2x3, 3x3)
#  B) supressão de erro do Runtime: dynamical decoupling e Pauli twirling (2x2, 2x3)
#  C) HWFC condicionado em um circuito só, com medição no meio (2x4 e 4x4, 8 qubits)
#
# python exp03.py --modo sim                      -> FakeTorino local (confere tudo, sem gastar chip)
# python exp03.py --modo chip --backend ibm_kingston   -> envia os jobs e salva os ids
# python exp03.py --coletar                       -> busca os resultados dos jobs salvos
import argparse, csv, json, math, os, time
import numpy as np
from qiskit import transpile
from qiskit_ibm_runtime import SamplerV2
from qiskit_aer import AerSimulator
from qiskit_ibm_runtime.fake_provider import FakeTorino

from tiles import TILESETS
from core import is_valid, map_key
from qwfc import bitstring_to_grid
import qwfc, qwfc_podado, hwfc_dinamico

JOBS = "results/exp03_jobs.json"


def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def casos():
    # (grupo, nome, tileset, R, C, função que monta o circuito)
    out = []
    for tsn in ["costa", "direcional"]:
        ts = TILESETS[tsn]()
        for R, C in [(2, 2), (2, 3), (3, 3)]:
            out.append(("base", "original", tsn, R, C, lambda ts=ts, R=R, C=C: qwfc.build_circuit(ts, R, C)))
            out.append(("base", "podado", tsn, R, C,
                        lambda ts=ts, R=R, C=C: qwfc_podado.build_circuit(ts, R, C, podar_impossiveis=True)))
        for R, C in [(2, 4), (4, 4)]:
            out.append(("hwfc", "hwfc dinâmico", tsn, R, C, lambda ts=ts, R=R, C=C: hwfc_dinamico.build_circuit(ts, R, C)))
    return out


def supressao(nome):
    # opções do Sampler para cada grupo de jobs
    if nome == "dd":
        return {"dynamical_decoupling": {"enable": True, "sequence_type": "XpXm"}}
    if nome == "twirling":
        return {"twirling": {"enable_gates": True, "enable_measure": True, "num_randomizations": 16, "shots_per_randomization": "auto"}}
    if nome == "dd+twirling":
        return {**supressao("dd"), **supressao("twirling")}
    return {}


def preparar(backend, seed):
    circs, info = [], []
    for grupo, nome, tsn, R, C, f in casos():
        qc = f()
        tq = transpile(qc, backend=backend, optimization_level=3, seed_transpiler=seed)
        ops = tq.count_ops()
        n2q = int(sum(v for k, v in ops.items() if k in ("cz", "ecr", "cx", "swap")))
        circs.append(tq)
        info.append({"grupo": grupo, "circuito": nome, "tileset": tsn, "grid": f"{R}x{C}",
                     "qubits_logicos": qc.num_qubits, "portas_2q": n2q, "profundidade": tq.depth(),
                     "layout": list(tq.layout.final_index_layout()) if tq.layout else None})
    return circs, info


def lotes(info):
    # quais circuitos vão em cada job (índices em info)
    base = [k for k, x in enumerate(info) if x["grupo"] == "base"]
    pequenos = [k for k in base if x_grid(info[k]) in ("2x2", "2x3")]
    hw = [k for k, x in enumerate(info) if x["grupo"] == "hwfc"]
    return [("sem supressão", base, ""), ("dd", pequenos, "dd"), ("twirling", pequenos, "twirling"),
            ("dd+twirling", pequenos, "dd+twirling"), ("sem supressão", hw, "")]


def x_grid(x):
    return x["grid"]


def contar(counts, R, C, ts):
    n = sum(counts.values())
    ok = sum(v for b, v in counts.items() if is_valid(bitstring_to_grid(b.replace(" ", ""), R, C), ts))
    unicos = len({map_key(bitstring_to_grid(b.replace(" ", ""), R, C)) for b in counts
                  if is_valid(bitstring_to_grid(b.replace(" ", ""), R, C), ts)})
    return ok, n, unicos


def linhas(info, idx, pubres, supr, backend_name, job_id):
    rows = []
    for k, pub in zip(idx, pubres):
        x = info[k]; R, C = map(int, x["grid"].split("x")); ts = TILESETS[x["tileset"]]()
        ok, n, u = contar(pub if isinstance(pub, dict) else pub.data.c.get_counts(), R, C, ts)
        lo, hi = wilson(ok, n)
        rows.append({**{kk: v for kk, v in x.items() if kk != "layout"}, "backend": backend_name, "supressao": supr or "nenhuma",
                     "medicoes": n, "validos": ok / n, "ic95_inf": lo, "ic95_sup": hi,
                     "mapas_validos_unicos": u, "job": job_id})
    return rows


def salvar(rows, nome):
    os.makedirs("results", exist_ok=True)
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(f"results/{nome}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    json.dump(rows, open(f"results/{nome}.json", "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--modo", choices=["sim", "chip"], default="sim")
    ap.add_argument("--backend", default="ibm_kingston")
    ap.add_argument("--shots", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--coletar", action="store_true")
    ap.add_argument("--so-mostrar", action="store_true", help="só monta e mostra os circuitos, não envia")
    a = ap.parse_args()

    if a.coletar:
        from qiskit_ibm_runtime import QiskitRuntimeService
        reg = json.load(open(JOBS)); svc = QiskitRuntimeService(); rows = []
        for j in reg["jobs"]:
            job = svc.job(j["id"])
            print(j["id"], j["lote"], job.status())
            if job.status() != "DONE":
                continue
            res = job.result()
            rows += linhas(reg["info"], j["idx"], list(res), j["supressao"], reg["backend"], j["id"])
            m = job.metrics(); j["tempo_qpu_s"] = m.get("usage", {}).get("quantum_seconds")
        json.dump(reg, open(JOBS, "w"), indent=1, ensure_ascii=False)
        salvar(rows, "exp03_chip")
        for r in rows:
            print(f"{r['supressao']:12s} {r['circuito']:14s} {r['tileset']:10s} {r['grid']} 2q={r['portas_2q']:4d} "
                  f"válidos {r['validos']:.3f} [{r['ic95_inf']:.3f}, {r['ic95_sup']:.3f}]")
        print("tempo de chip (s):", [j.get("tempo_qpu_s") for j in reg["jobs"]])
        raise SystemExit

    if a.modo == "sim":
        backend = FakeTorino()
    else:
        from qiskit_ibm_runtime import QiskitRuntimeService
        backend = QiskitRuntimeService().backend(a.backend)
    t0 = time.perf_counter()
    circs, info = preparar(backend, a.seed)
    print(f"transpilação: {time.perf_counter() - t0:.0f} s")
    for x in info:
        print(f"{x['grupo']:5s} {x['circuito']:14s} {x['tileset']:10s} {x['grid']} qubits={x['qubits_logicos']:2d} "
              f"2q={x['portas_2q']:4d} prof={x['profundidade']}")
    if a.so_mostrar:
        raise SystemExit

    plano = lotes(info)
    if a.modo == "sim":
        rows = []
        for nome, idx, supr in plano:
            idx = [k for k in idx if info[k]["grid"] != "3x3"]  # 3x3 com ruído leva ~13 min por caso
            if supr or not idx:
                continue  # supressão só faz sentido no chip
            sim = AerSimulator.from_backend(backend, seed_simulator=a.seed)
            # um circuito por vez: em lote o Aer estoura a memória
            cnts = [sim.run(circs[k], shots=a.shots).result().get_counts() for k in idx]
            rows += linhas(info, idx, cnts, supr, "FakeTorino", "local")
        salvar(rows, "exp03_sim")
        for r in rows:
            print(f"{r['circuito']:14s} {r['tileset']:10s} {r['grid']} 2q={r['portas_2q']:4d} válidos {r['validos']:.3f}")
        raise SystemExit

    reg = {"backend": a.backend, "shots": a.shots, "seed": a.seed, "info": info, "jobs": []}
    for nome, idx, supr in plano:
        sampler = SamplerV2(mode=backend, options=supressao(supr))
        job = sampler.run([circs[k] for k in idx], shots=a.shots)
        reg["jobs"].append({"lote": nome, "supressao": supr, "idx": idx, "id": job.job_id()})
        json.dump(reg, open(JOBS, "w"), indent=1, ensure_ascii=False)
        print("enviado:", nome, job.job_id())
