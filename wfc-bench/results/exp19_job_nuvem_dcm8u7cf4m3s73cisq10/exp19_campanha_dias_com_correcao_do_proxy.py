"""Exp. 19: campanha em vários dias com os MESMOS circuitos transpilados (mesmos qubits físicos), para separar
o efeito do dia (calibração) do efeito do layout, como pediu a revisão do artigo.

Fluxo:
    python exp19_campanha_dias.py preparar --backend ibm_kingston   # transpila uma vez e grava os circuitos (QPY)
    python exp19_campanha_dias.py submit                            # 1 job por dia com os mesmos circuitos
    python exp19_campanha_dias.py fetch                             # baixa as contagens dos jobs concluídos
    python exp19_campanha_dias.py analisar                          # taxa por caso e por dia, com IC de Wilson
    python exp19_campanha_dias.py simular --fake FakeTorino         # ensaio local do fluxo inteiro, sem IBM

Circuitos: os 4 casos pequenos (costa e direcional, 2x2 e 2x3) e o 3x3 costa e direcional, original e podado
(exp16_lib), e o 3x3 costa com casas obrigatórias (litoral e pico), ordem fixa com e sem pré-propagação (Exp. 21),
1000 medições cada: 12 circuitos por job.
Credenciais: IBM_QUANTUM_TOKEN e IBM_QUANTUM_CRN nas variáveis de ambiente, ou a conta salva com
QiskitRuntimeService.save_account(). Nada de credencial é gravado aqui.
"""
import argparse, json, math, os, sys, time
from tiles import TILESETS
from core import is_valid
import qwfc
from exp16_lib import build_circuit_sem_estados_impossiveis

QPY, META, JOBS, COUNTS, OUT = ("results/exp19_circuitos.qpy", "results/exp19_meta.json", "results/exp19_jobs.json",
                                "results/exp19_counts.json", "results/exp19.json")
CASOS = [("costa", "2x2", "original"), ("direcional", "2x2", "original"), ("costa", "2x3", "original"),
         ("direcional", "2x3", "original"), ("costa", "3x3", "original"), ("direcional", "3x3", "original"),
         ("costa", "3x3", "podado"), ("direcional", "3x3", "podado"),
         # casas obrigatórias (Exp. 21): ordem fixa com e sem domínios pré-propagados
         ("costa", "3x3", "fixa:litoral"), ("costa", "3x3", "fixa_pre:litoral"),
         ("costa", "3x3", "fixa:pico"), ("costa", "3x3", "fixa_pre:pico")]
SHOTS, SEED = 1000, 2026


def servico():
    from qiskit_ibm_runtime import QiskitRuntimeService
    tok, crn = os.environ.get("IBM_QUANTUM_TOKEN"), os.environ.get("IBM_QUANTUM_CRN")
    if tok and crn:
        # o proxy da nuvem bloqueia a validação da instância; como o CRN já é informado, devolvemos a própria instância
        QiskitRuntimeService.instances = lambda self: [{"crn": crn, "plan": "open", "name": "open-instance"}]
        return QiskitRuntimeService(channel="ibm_quantum_platform", token=tok, instance=crn)
    try:
        return QiskitRuntimeService()  # conta salva pelo próprio usuário
    except Exception as e:
        sys.exit("Sem credencial da IBM: defina IBM_QUANTUM_TOKEN e IBM_QUANTUM_CRN ou salve a conta "
                 "com QiskitRuntimeService.save_account(). (" + type(e).__name__ + ")")


def carregar(p, padrao):
    return json.load(open(p)) if os.path.exists(p) else padrao


def dominio(ts, g, v):
    """Domínios das casas para os casos com casas obrigatórias; None nos demais."""
    if ":" not in v: return None
    from exp21_pre_propagado import dominios, pre_propagar
    versao, cen = v.split(":"); R, C = map(int, g.split("x")); d = dominios(cen, R, C)
    return pre_propagar(TILESETS[ts](), d) if versao == "fixa_pre" else d


def montar():
    from exp21_pre_propagado import circuito_dom
    out = []
    for ts, g, v in CASOS:
        R, C = map(int, g.split("x")); t = TILESETS[ts](); d = dominio(ts, g, v)
        if d is not None: out.append(circuito_dom(t, d))
        else: out.append(qwfc.build_circuit(t, R, C) if v == "original" else build_circuit_sem_estados_impossiveis(t, R, C))
    return out


def transpilar(backend):
    from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
    pm = generate_preset_pass_manager(backend=backend, optimization_level=3, seed_transpiler=SEED)
    tq = [pm.run(qc) for qc in montar()]
    meta = []
    for (ts, g, v), q in zip(CASOS, tq):
        ops = q.count_ops(); q2 = sum(int(n) for k, n in ops.items() if k in ("cx", "ecr", "cz", "swap"))
        fis = sorted({q.find_bit(b).index for ins in q.data for b in ins.qubits})
        meta.append({"tileset": ts, "grid": g, "versao": v, "portas_2q": q2, "profundidade": q.depth(), "qubits_fisicos": fis})
    return tq, meta


def calibracao(backend, meta):
    """Erros do dia nos qubits usados: leitura e porta de 2 qubits (pelo Target do backend)."""
    alvo = backend.target; usados = sorted({i for m in meta for i in m["qubits_fisicos"]})
    leitura = {i: getattr(alvo["measure"].get((i,)), "error", None) for i in usados if "measure" in alvo}
    op2 = next((o for o in ("cz", "ecr", "cx") if o in alvo), None); e2 = []
    if op2:
        for qa, props in alvo[op2].items():
            if props is not None and qa[0] in usados and qa[1] in usados and props.error is not None: e2.append(props.error)
    med = lambda xs: sorted(xs)[len(xs) // 2] if xs else None
    return {"porta_2q": op2, "erro_2q_mediano": med(e2), "erro_leitura_mediano": med([x for x in leitura.values() if x is not None])}


def taxa(counts, ts, g, v="original"):
    """Mapa válido = respeita as regras de vizinhança e, nos casos com casas obrigatórias, também essas casas
    (o ruído pode trocar os bits de uma casa obrigatória)."""
    R, C = map(int, g.split("x")); t = TILESETS[ts]()
    obrig = None
    if ":" in v:
        from exp21_pre_propagado import dominios
        obrig = dominios(v.split(":")[1], R, C)
    def ok_mapa(m):
        if not is_valid(m, t): return False
        return obrig is None or all(obrig[i, j, m[i, j]] for i in range(R) for j in range(C))
    ok = sum(n * ok_mapa(qwfc.bitstring_to_grid(b.replace(" ", ""), R, C)) for b, n in counts.items())
    return ok, sum(counts.values())


def wilson(k, n, z=1.959964):
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def preparar(a):
    from qiskit import qpy
    be = servico().backend(a.backend); tq, meta = transpilar(be)
    with open(QPY, "wb") as f: qpy.dump(tq, f)
    json.dump({"backend": be.name, "transpilado_em": time.strftime("%Y-%m-%d %H:%M:%S"), "seed_transpiler": SEED,
               "shots": SHOTS, "casos": meta}, open(META, "w"), indent=1)
    for m in meta: print(m["tileset"], m["grid"], m["versao"], m["portas_2q"], "portas 2q")


def submit(a):
    from qiskit import qpy
    from qiskit_ibm_runtime import SamplerV2
    M = json.load(open(META)); be = servico().backend(M["backend"])
    with open(QPY, "rb") as f: tq = qpy.load(f)
    job = SamplerV2(mode=be).run(tq, shots=SHOTS)
    D = carregar(JOBS, {"jobs": []})
    D["jobs"].append({"job_id": job.job_id(), "backend": be.name, "enviado_em": time.strftime("%Y-%m-%d %H:%M:%S"),
                      "calibracao": calibracao(be, M["casos"])})
    json.dump(D, open(JOBS, "w"), indent=1); print("enviado", be.name, job.job_id())


def fetch(a):
    svc = servico(); D = carregar(JOBS, {"jobs": []}); C = carregar(COUNTS, {})
    for j in D["jobs"]:
        if j["job_id"] in C: continue
        job = svc.job(j["job_id"]); st = str(job.status())
        if "DONE" not in st.upper(): print(j["job_id"], st); continue
        res = job.result(); uso = job.usage() if hasattr(job, "usage") else None
        C[j["job_id"]] = {"counts": [r.data.c.get_counts() for r in res], "uso_qpu_s": uso}
        print("baixado", j["job_id"], "QPU", uso, "s")
    json.dump(C, open(COUNTS, "w"))


def analisar(a):
    M = json.load(open(META)); D = carregar(JOBS, {"jobs": []}); C = carregar(COUNTS, {}); out = []
    for j in D["jobs"]:
        if j["job_id"] not in C: continue
        for m, cnt in zip(M["casos"], C[j["job_id"]]["counts"]):
            k, n = taxa(cnt, m["tileset"], m["grid"], m["versao"]); lo, hi = wilson(k, n)
            out.append({"dia": j["enviado_em"][:10], "job_id": j["job_id"], **{x: m[x] for x in ("tileset", "grid", "versao", "portas_2q")},
                        "validos": k, "medicoes": n, "taxa": k / n, "ic95": [lo, hi], **j["calibracao"]})
    json.dump(out, open(OUT, "w"), indent=1)
    for r in out: print(r["dia"], r["tileset"], r["grid"], r["versao"], f"{r['taxa']:.3f} [{r['ic95'][0]:.3f}, {r['ic95'][1]:.3f}]")


def simular(a):
    """Ensaio local: transpila para um backend falso, roda no Aer com o ruído dele e calcula as taxas."""
    from qiskit_ibm_runtime import fake_provider
    from qiskit_aer import AerSimulator
    be = getattr(fake_provider, a.fake)(); tq, meta = transpilar(be); sim = AerSimulator.from_backend(be)
    print("calibração do retrato:", calibracao(be, meta), flush=True)
    rows = []
    for m, q in zip(meta, tq):  # um circuito por vez; o 3x3 com ruído é lento, então usa menos medições
        sh = a.shots if m["grid"] != "3x3" else min(a.shots, 300); t0 = time.time()
        k, n = taxa(sim.run(q, shots=sh, seed_simulator=SEED).result().get_counts(), m["tileset"], m["grid"], m["versao"]); lo, hi = wilson(k, n)
        rows.append({**m, "medicoes": n, "validos": k, "taxa": k / n, "ic95": [lo, hi], "segundos": round(time.time() - t0, 1)})
        print(f"{m['tileset']:10s} {m['grid']} {m['versao']:8s} {m['portas_2q']:4d} portas  {k/n:.3f} [{lo:.3f}, {hi:.3f}]  ({n} medições, {time.time()-t0:.0f} s)", flush=True)
    json.dump({"backend_falso": a.fake, "rodado_em": time.strftime("%Y-%m-%d %H:%M:%S"), "casos": rows}, open("results/exp19_simulado.json", "w"), indent=1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("modo", choices=["preparar", "submit", "fetch", "analisar", "simular"])
    ap.add_argument("--backend", default="ibm_kingston"); ap.add_argument("--fake", default="FakeTorino"); ap.add_argument("--shots", type=int, default=SHOTS)
    a = ap.parse_args(); globals()[a.modo](a)
