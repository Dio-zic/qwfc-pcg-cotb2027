"""Experimento 4: QWFC em computador quântico IBM real (plano gratuito 'open').

Credenciais vêm só de variáveis de ambiente (nunca grave no código):
    IBM_QUANTUM_TOKEN  chave de API da IBM Quantum Platform
    IBM_QUANTUM_CRN    CRN da instância (ex.: open-instance)

Uso:
    python exp04_ibm_real.py check                      # só confere login e lista chips (não gasta tempo de chip)
    python exp04_ibm_real.py estimar                    # mostra custo do circuito transpilado, sem enviar
    python exp04_ibm_real.py submit --backend ibm_fez   # envia 1 job com os circuitos (grava os IDs)
    python exp04_ibm_real.py fetch                      # busca resultados dos jobs e calcula as métricas
    python exp04_ibm_real.py local --fake FakeTorino    # teste local do fluxo, sem IBM

O plano 'open' não aceita sessões nem batches; um job com vários circuitos (PUBs) é o que cabe.
"""
import argparse, csv, json, os, sys, time
import numpy as np

from tiles import TILESETS
from core import exact_target, exact_sequential, map_key
from exp01 import summarize
import qwfc

CASOS = [("costa", "2x2"), ("direcional", "2x2"), ("costa", "2x3"), ("direcional", "2x3")]
JOBS = "results/exp04_jobs.json"


def servico():
    from qiskit_ibm_runtime import QiskitRuntimeService
    tok, crn = os.environ.get("IBM_QUANTUM_TOKEN"), os.environ.get("IBM_QUANTUM_CRN")
    if not tok or not crn:
        sys.exit("Faltam IBM_QUANTUM_TOKEN e/ou IBM_QUANTUM_CRN nas variáveis de ambiente.")
    # A validação da instância consulta api.global-search-tagging.cloud.ibm.com, que o proxy do
    # ambiente na nuvem bloqueia. Como já informamos o CRN, devolvemos a própria instância.
    QiskitRuntimeService.instances = lambda self: [{"crn": crn, "plan": "open", "name": "open-instance"}]
    return QiskitRuntimeService(channel="ibm_quantum_platform", token=tok, instance=crn)


def circuitos(backend, opt=3):
    from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
    pm = generate_preset_pass_manager(backend=backend, optimization_level=opt, seed_transpiler=2026)
    out = []
    for tsname, g in CASOS:
        R, C = map(int, g.split("x"))
        qc = qwfc.build_circuit(TILESETS[tsname](), R, C)
        out.append((tsname, g, pm.run(qc)))
    return out


def custo(tqc):
    ops = tqc.count_ops()
    q2 = {k: int(v) for k, v in ops.items() if k in ("cx", "ecr", "cz", "swap")}
    return {"portas_2q": sum(q2.values()), "tipo_2q": "+".join(sorted(q2)), "profundidade": tqc.depth()}


def metricas(tsname, g, counts, extra):
    R, C = map(int, g.split("x"))
    ts = TILESETS[tsname]()
    target, qexact = exact_target(ts, R, C), exact_sequential(ts, R, C)
    maps = []
    for bits, c in counts.items():
        maps += [map_key(qwfc.bitstring_to_grid(bits.replace(" ", ""), R, C))] * c
    r, _ = summarize("QWFC chip real", ts, R, C, maps, {}, target, qexact)
    # IC95 de Wilson para a taxa de válidos
    n, k = len(maps), round(r["taxa_validos"] * len(maps))
    z = 1.96; p = k / n; d = 1 + z * z / n
    cen = (p + z * z / (2 * n)) / d; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    r.update(extra); r.update({"ic95_validos_inf": cen - h, "ic95_validos_sup": cen + h})
    return r


def salvar(rows, base):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(base + ".csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    json.dump(rows, open(base + ".json", "w"), indent=1, ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "estimar", "submit", "fetch", "local"])
    ap.add_argument("--backend", default=None, help="ex.: ibm_fez; se omitido, usa o menos ocupado")
    ap.add_argument("--shots", type=int, default=1000)
    ap.add_argument("--fake", default="FakeTorino")
    a = ap.parse_args()
    os.makedirs("results", exist_ok=True)

    if a.cmd == "local":
        from qiskit_ibm_runtime import fake_provider
        from qiskit_aer import AerSimulator
        be = getattr(fake_provider, a.fake)()
        sim = AerSimulator.from_backend(be, seed_simulator=7 * 100003)
        rows = []
        for tsname, g, tqc in circuitos(be):
            counts = sim.run(tqc, shots=a.shots).result().get_counts()
            rows.append(metricas(tsname, g, counts, {"backend": a.fake + " (simulado)", **custo(tqc)}))
            print(tsname, g, f"válidos {rows[-1]['taxa_validos']:.3f}", custo(tqc))
        salvar(rows, "results/exp04_local")
        return

    svc = servico()
    if a.cmd == "check":
        print("Login OK. Chips disponíveis nesta instância:")
        for b in svc.backends():
            print(" ", b.name, b.num_qubits, "qubits | fila:", b.status().pending_jobs, "| operacional:", b.status().operational)
        return

    be = svc.backend(a.backend) if a.backend else svc.least_busy(operational=True, simulator=False, min_num_qubits=12)
    if a.cmd == "estimar":
        print("Chip:", be.name)
        for tsname, g, tqc in circuitos(be):
            print(tsname, g, custo(tqc))
        return

    if a.cmd == "submit":
        from qiskit_ibm_runtime import SamplerV2
        circs = circuitos(be)
        job = SamplerV2(mode=be).run([tqc for _, _, tqc in circs], shots=a.shots)
        meta = {"job_id": job.job_id(), "backend": be.name, "shots": a.shots, "enviado_em": time.strftime("%Y-%m-%d %H:%M:%S"),
                "casos": [{"tileset": t, "grid": g, **custo(q)} for t, g, q in circs]}
        json.dump(meta, open(JOBS, "w"), indent=1)
        print("Job enviado:", meta["job_id"], "em", be.name, "| estado:", job.status())
        return

    if a.cmd == "fetch":
        meta = json.load(open(JOBS))
        job = svc.job(meta["job_id"])
        st = str(job.status())
        print("Estado do job:", st)
        if "DONE" not in st.upper():
            return
        res = job.result()
        rows = []
        for i, caso in enumerate(meta["casos"]):
            counts = res[i].data.c.get_counts()
            rows.append(metricas(caso["tileset"], caso["grid"], counts,
                                 {"backend": meta["backend"], "job_id": meta["job_id"], "shots": meta["shots"],
                                  "portas_2q": caso["portas_2q"], "tipo_2q": caso["tipo_2q"], "profundidade": caso["profundidade"]}))
            print(caso["tileset"], caso["grid"], f"válidos {rows[-1]['taxa_validos']:.3f}")
        salvar(rows, "results/exp04")


if __name__ == "__main__":
    main()
