"""Exp. 11: HWFC condicionado (Heese) rodado em chip real, sem sessões.

Como o plano gratuito não tem sessões, não dá para decidir o circuito do bloco seguinte depois de medir o anterior.
Solução: enviamos de uma vez TODOS os circuitos de bloco 2x2 possíveis (um por contexto de bordas: esquerda L, topo T),
e montamos os mapas 4x4 depois, de forma clássica: para cada mapa sorteamos uma amostra do circuito cujo contexto
é o das bordas já escolhidas. Cada mapa só usa amostras de circuitos coerentes com o que veio antes (é o mesmo
resultado de rodar o híbrido ao vivo, com o custo de 1 job por conjunto de peças).

Uso: python exp11_hwfc_cond_chip.py submit --backend ibm_kingston --shots 100 | fetch | local
"""
import argparse, itertools, json, os, sys, time
import numpy as np
from tiles import TILESETS
from core import NONE, is_valid, map_key, era_features, tvd
from exp01 import era_hist
from exp05 import amostrador_seq
from exp09_hwfc2 import bloco_circuito, resumo
from exp04_ibm_real import servico
import qwfc

JOBS = "results/exp11_jobs.json"; N = 1000


def contextos(ts):
    W = range(ts.n if hasattr(ts, "n") else len(ts.names))
    ks = [((NONE, NONE), (NONE, NONE))]
    ks += [((a, b), (NONE, NONE)) for a in W for b in W]
    ks += [((NONE, NONE), (a, b)) for a in W for b in W]
    ks += [((a, b), (c, d)) for a in W for b in W for c in W for d in W]
    return ks


def montar(ts, dados, rng, n):
    """dados: contexto -> lista de strings de bits medidos."""
    Gs, faltas = [], 0
    maps = []
    for _ in range(n):
        G = np.full((4, 4), -1); ok = True
        for bi in range(2):
            for bj in range(2):
                L = (int(G[2 * bi, 2 * bj - 1]), int(G[2 * bi + 1, 2 * bj - 1])) if bj else (NONE, NONE)
                T = (int(G[2 * bi - 1, 2 * bj]), int(G[2 * bi - 1, 2 * bj + 1])) if bi else (NONE, NONE)
                if any(v < 0 and v != NONE for v in L + T): ok = False; break
                amost = dados.get((L, T))
                if not amost: ok = False; faltas += 1; break
                G[2 * bi:2 * bi + 2, 2 * bj:2 * bj + 2] = qwfc.bitstring_to_grid(amost[rng.integers(len(amost))], 2, 2)
        if ok and is_valid(G, ts): maps.append(map_key(G))
    return maps, faltas


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["submit", "fetch", "local"])
    ap.add_argument("--backend"); ap.add_argument("--shots", type=int, default=100); ap.add_argument("--fake", default="FakeTorino")
    a = ap.parse_args(); os.makedirs("results", exist_ok=True)
    if a.cmd == "local":
        from qiskit_ibm_runtime import fake_provider
        from qiskit_aer import AerSimulator
        from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
        be = getattr(fake_provider, a.fake)(); sim = AerSimulator.from_backend(be); pm = generate_preset_pass_manager(backend=be, optimization_level=3, seed_transpiler=2026)
        out = []
        for tsn in ("costa", "direcional"):
            ts = TILESETS[tsn](); dados = {}
            for i, k in enumerate(contextos(ts)):
                qc = pm.run(bloco_circuito(ts, *k)); res = sim.run(qc, shots=a.shots, seed_simulator=(i + 1) * 100003 % 2**31).result().get_counts()
                dados[k] = [b.replace(" ", "") for b, c in res.items() for _ in range(c)]
            out.append(avalia(ts, tsn, dados, a.fake + " (simulado)", a.shots))
        json.dump(out, open("results/exp11_local.json", "w"), indent=1, ensure_ascii=False); return
    svc = servico(); be = svc.backend(a.backend)
    if a.cmd == "submit":
        from qiskit_ibm_runtime import SamplerV2
        from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
        pm = generate_preset_pass_manager(backend=be, optimization_level=3, seed_transpiler=2026)
        meta = {"backend": be.name, "shots": a.shots, "enviado_em": time.strftime("%Y-%m-%d %H:%M:%S"), "jobs": {}}
        for tsn in ("costa", "direcional"):
            ts = TILESETS[tsn](); ks = contextos(ts)
            tq = [pm.run(bloco_circuito(ts, *k)) for k in ks]
            g2 = [sum(v for kk, v in q.count_ops().items() if kk in ("cz", "cx", "ecr")) for q in tq]
            job = SamplerV2(mode=be).run(tq, shots=a.shots)
            meta["jobs"][tsn] = {"job_id": job.job_id(), "n_circuitos": len(ks), "portas_2q_media": float(np.mean(g2)), "contextos": [json.dumps(k) for k in ks]}
            print(tsn, job.job_id(), len(ks), "circuitos, portas 2q média", np.mean(g2), flush=True)
        json.dump(meta, open(JOBS, "w"), indent=1); return
    if a.cmd == "fetch":
        meta = json.load(open(JOBS)); svc_ = svc; out = []
        for tsn, j in meta["jobs"].items():
            job = svc_.job(j["job_id"]); st = str(job.status()); print(tsn, st)
            if "DONE" not in st.upper(): return
            res = job.result(); ts = TILESETS[tsn](); dados = {}
            for i, ks in enumerate(j["contextos"]):
                k = json.loads(ks); k = (tuple(k[0]), tuple(k[1]))
                cnt = res[i].data.c.get_counts(); dados[k] = [b for b, c in cnt.items() for _ in range(c)]
            d = avalia(ts, tsn, dados, meta["backend"], meta["shots"]); d["portas_2q_media"] = j["portas_2q_media"]; d["job_id"] = j["job_id"]; out.append(d); print(d)
        json.dump(out, open("results/exp11.json", "w"), indent=1, ensure_ascii=False)


def avalia(ts, tsn, dados, fonte, shots):
    ideal = [m for m in amostrador_seq(ts, 4, 4, np.random.default_rng(5), 2000) if is_valid(np.array(m).reshape(4, 4), ts)]
    ref = era_hist([(era_features(np.array(m).reshape(4, 4), ts), 1.0) for m in ideal])
    rng = np.random.default_rng(11); maps, faltas = montar(ts, dados, rng, N)
    # taxa de blocos 2x2 válidos por contexto (só olha o bloco, sem bordas)
    return {"tileset": tsn, "fonte": fonte, "shots_por_circuito": shots, "circuitos": len(dados), "faltas": faltas, **resumo(ts, maps, N, ref)}


if __name__ == "__main__":
    main()
