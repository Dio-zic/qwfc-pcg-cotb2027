"""Experimentos 5 e 6 no chip IBM real.

Exp. 5, mitigação de erro de leitura: calibração por qubit (todos em |0> e todos em |1>, medidos
em paralelo nos mesmos qubits físicos do circuito) + inversa tensorial da matriz de confusão.
Exp. 6, HWFC: blocos 2x2 amostrados no chip, costurados classicamente em grids 4x4.

Credenciais só por variável de ambiente (IBM_QUANTUM_TOKEN, IBM_QUANTUM_CRN).
    python exp05.py submit --backend ibm_kingston
    python exp05.py fetch        # baixa as contagens brutas (results/exp05_counts.json)
    python exp05.py analisar     # M3 + HWFC, offline, a partir das contagens guardadas
"""
import argparse, json, os, sys, time
import numpy as np

from tiles import TILESETS
from core import exact_target, exact_sequential, map_key, is_valid, conditional, NONE, era_features
from exp01 import summarize, era_hist
from core import tvd
import qwfc
from exp04_ibm_real import servico, custo

PEQ = [("costa", "2x2"), ("direcional", "2x2"), ("costa", "2x3"), ("direcional", "2x3")]
GRD = [("costa", "3x3"), ("direcional", "3x3"), ("costa", "4x4"), ("direcional", "4x4")]
JOB5 = "results/exp05_job.json"
COUNTS = "results/exp05_counts.json"
OLD_JOBS = {"ibm_kingston": "dbpe87s4148s739ufnbg", "ibm_marrakesh": "dbpeep0ou4as73cthks0"}


def medidos(tqc):
    """clbit -> qubit físico medido."""
    m = {}
    for inst in tqc.data:
        if inst.operation.name == "measure":
            m[tqc.find_bit(inst.clbits[0]).index] = tqc.find_bit(inst.qubits[0]).index
    return [m[k] for k in sorted(m)]


def cal_circuits(be, fis, pm):
    from qiskit import QuantumCircuit
    out = []
    for ones in (False, True):
        qc = QuantumCircuit(be.num_qubits, len(fis))
        if ones:
            for q in fis: qc.x(q)
        for k, q in enumerate(fis): qc.measure(q, k)
        out.append(pm.run(qc))
    return out


def submit(a):
    from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
    from qiskit_ibm_runtime import SamplerV2
    svc = servico(); be = svc.backend(a.backend)
    pm = generate_preset_pass_manager(backend=be, optimization_level=3, seed_transpiler=2026)
    pm0 = generate_preset_pass_manager(backend=be, optimization_level=0)
    pubs, meta = [], []
    for ts, g in PEQ + GRD:
        R, C = map(int, g.split("x"))
        t = pm.run(qwfc.build_circuit(TILESETS[ts](), R, C))
        fis = medidos(t)
        entry = {"tileset": ts, "grid": g, "fis": fis, **custo(t), "pub": len(pubs)}
        pubs.append(t)
        if (ts, g) in PEQ:  # calibração só para os grids pequenos
            c0, c1 = cal_circuits(be, fis, pm0)
            entry["pub_cal0"], entry["pub_cal1"] = len(pubs), len(pubs) + 1
            pubs += [c0, c1]
        meta.append(entry)
    job = SamplerV2(mode=be).run(pubs, shots=a.shots)
    json.dump({"job_id": job.job_id(), "backend": be.name, "shots": a.shots,
               "enviado_em": time.strftime("%Y-%m-%d %H:%M:%S"), "casos": meta}, open(JOB5, "w"), indent=1)
    print("Job enviado:", job.job_id(), be.name, "PUBs:", len(pubs), "| estado:", job.status())


def fetch(a):
    svc = servico()
    meta = json.load(open(JOB5)); job = svc.job(meta["job_id"]); st = str(job.status())
    print("Estado do job:", st)
    if "DONE" not in st.upper(): return
    res = job.result(); out = {"meta": meta, "novo": {}, "antigos": {}}
    for c in meta["casos"]:
        d = {"counts": res[c["pub"]].data.c.get_counts()}
        if "pub_cal0" in c:
            d["cal0"] = res[c["pub_cal0"]].data.c.get_counts()
            d["cal1"] = res[c["pub_cal1"]].data.c.get_counts()
        out["novo"][f'{c["tileset"]}_{c["grid"]}'] = d
    for chip, jid in OLD_JOBS.items():  # blocos 2x2 dos Exp. 4/4b, usados como reserva do HWFC
        om = json.load(open(f"results/exp04_{chip.split('_')[1]}_jobs.json"))
        r = svc.job(jid).result()
        out["antigos"][chip] = {f'{c["tileset"]}_{c["grid"]}': r[i].data.c.get_counts() for i, c in enumerate(om["casos"])}
    json.dump(out, open(COUNTS, "w"))
    print("Contagens salvas em", COUNTS)


# ---------- análise ----------
def mitigar(counts, cal0, cal1, shots):
    """Inversa tensorial por qubit. Retorna contagens inteiras (somam shots) após cortar negativos."""
    n = len(next(iter(counts)).replace(" ", ""))
    def marg(cal):
        tot = sum(cal.values()); p1 = np.zeros(n)
        for b, c in cal.items():
            b = b.replace(" ", "")[::-1]
            for k in range(n):
                if b[k] == "1": p1[k] += c
        return p1 / tot
    e01 = marg(cal0)        # P(ler 1 | preparado 0)
    e10 = 1 - marg(cal1)    # P(ler 0 | preparado 1)
    p = np.zeros(2 ** n)
    for b, c in counts.items(): p[int(b.replace(" ", ""), 2)] += c
    p = (p / p.sum()).reshape((2,) * n)
    for k in range(n):
        A = np.array([[1 - e01[k], e10[k]], [e01[k], 1 - e10[k]]])  # leitura = A @ verdadeiro
        ax = n - 1 - k  # eixo 0 = bit mais significativo = clbit n-1
        p = np.moveaxis(np.tensordot(np.linalg.inv(A), p, axes=([1], [ax])), 0, ax)
    p = np.clip(p.ravel(), 0, None); p /= p.sum()
    raw = p * shots; c = np.floor(raw).astype(int)
    for i in np.argsort(-(raw - c))[: shots - c.sum()]: c[i] += 1
    return {format(i, f"0{n}b"): int(v) for i, v in enumerate(c) if v}, float(e01.mean()), float(e10.mean())


def amostrador_seq(ts, R, C, rng, N):
    """Gerador local linha a linha (= o que o QWFC ideal prepara). Retorna lista de mapas (tuplas)."""
    out = []
    for _ in range(N):
        g = np.zeros((R, C), dtype=int)
        for i in range(R):
            for j in range(C):
                p, _ = conditional(ts, g[i, j - 1] if j else NONE, g[i - 1, j] if i else NONE)
                g[i, j] = rng.choice(ts.n, p=p)
        out.append(map_key(g))
    return out


def blocos_validos(ts, counts):
    out = []
    for bits, c in counts.items():
        g = qwfc.bitstring_to_grid(bits.replace(" ", ""), 2, 2)
        if is_valid(g, ts): out += [g] * c
    return out


def hwfc(ts, pool, rng, N, R=4, C=4):
    """Costura classicamente blocos 2x2 do 'pool' em um grid RxC. Retorna (mapas válidos, nº de contradições)."""
    br, bc = R // 2, C // 2; mapas, contra = [], 0
    for _ in range(N):
        G = np.full((R, C), -1); ok = True
        for bi in range(br):
            for bj in range(bc):
                cand = []
                for idx in rng.permutation(len(pool))[:400]:  # busca limitada, como um sorteio com poucas tentativas
                    b = pool[idx]
                    if bj and not all(ts.H[G[2 * bi + r, 2 * bj - 1], b[r, 0]] for r in range(2)): continue
                    if bi and not all(ts.V[G[2 * bi - 1, 2 * bj + c], b[0, c]] for c in range(2)): continue
                    cand = b; break
                if len(cand) == 0: ok = False; break
                G[2 * bi:2 * bi + 2, 2 * bj:2 * bj + 2] = cand
            if not ok: break
        if ok and is_valid(G, ts): mapas.append(map_key(G))
        else: contra += 1
    return mapas, contra


def resumo_grande(ts, R, C, maps, ref_hist):
    v = [m for m in maps if is_valid(np.array(m).reshape(R, C), ts)]
    h = era_hist([(era_features(np.array(m).reshape(R, C), ts), 1.0) for m in v]) if v else {}
    return {"amostras": len(maps), "taxa_validos": len(v) / len(maps) if maps else float("nan"),
            "mapas_unicos_validos": len(set(v)), "tvd_era_ref": tvd(h, ref_hist) if (v and ref_hist) else float("nan")}


def analisar(a):
    D = json.load(open(COUNTS)); meta = D["meta"]; shots = meta["shots"]; linhas = []
    # ---- Exp. 5: M3 ----
    for c in meta["casos"]:
        if "pub_cal0" not in c: continue
        k = f'{c["tileset"]}_{c["grid"]}'; d = D["novo"][k]; R, C = map(int, c["grid"].split("x"))
        ts = TILESETS[c["tileset"]](); tgt, qex = exact_target(ts, R, C), exact_sequential(ts, R, C)
        mit, e01, e10 = mitigar(d["counts"], d["cal0"], d["cal1"], shots)
        for nome, cnt in (("sem mitigação", d["counts"]), ("com mitigação de leitura", mit)):
            maps = []
            for bits, n in cnt.items(): maps += [map_key(qwfc.bitstring_to_grid(bits.replace(" ", ""), R, C))] * n
            r, _ = summarize(nome, ts, R, C, maps, {}, tgt, qex)
            r.update({"backend": meta["backend"], "erro_leitura_0para1": e01, "erro_leitura_1para0": e10,
                      "portas_2q": c["portas_2q"]}); linhas.append(r)
    json.dump(linhas, open("results/exp05_m3.json", "w"), indent=1, ensure_ascii=False)
    # ---- grids grandes (QWFC direto no chip) ----
    rng = np.random.default_rng(5); grandes = []; ref = {}
    for ts_n, g in GRD:
        R, C = map(int, g.split("x")); ts = TILESETS[ts_n]()
        ideal = amostrador_seq(ts, R, C, rng, 2000)
        vid = [m for m in ideal if is_valid(np.array(m).reshape(R, C), ts)]
        ref[(ts_n, g)] = era_hist([(era_features(np.array(m).reshape(R, C), ts), 1.0) for m in vid])
        maps = []
        for bits, n in D["novo"][f"{ts_n}_{g}"]["counts"].items():
            maps += [map_key(qwfc.bitstring_to_grid(bits.replace(" ", ""), R, C))] * n
        r = {"tileset": ts_n, "grid": g, "metodo": "QWFC chip real", **resumo_grande(ts, R, C, maps, ref[(ts_n, g)])}
        ri = {"tileset": ts_n, "grid": g, "metodo": "QWFC ideal (amostrado)", **resumo_grande(ts, R, C, ideal, ref[(ts_n, g)])}
        grandes += [r, ri]
    # ---- Exp. 6: HWFC 4x4 ----
    hw = []
    for ts_n in ("costa", "direcional"):
        ts = TILESETS[ts_n](); k = f"{ts_n}_2x2"
        pools = {"ideal": None}
        for chip in D["antigos"]: pools[chip] = D["antigos"][chip][k]
        pools[meta["backend"] + " (job do Exp. 5)"] = D["novo"][k]["counts"]
        ex = exact_sequential(ts, 2, 2)
        for nome, cnt in pools.items():
            if cnt is None:
                p = [np.array(m).reshape(2, 2) for m in amostrador_seq(ts, 2, 2, rng, 1000)]
                pool = [g for g in p if is_valid(g, ts)]; frac_ok = len(pool) / 1000
            else:
                tot = sum(cnt.values()); pool = blocos_validos(ts, cnt); frac_ok = len(pool) / tot
            m, contra = hwfc(ts, pool, rng, 2000)
            r = {"tileset": ts_n, "grid": "4x4", "metodo": f"HWFC (blocos de {nome})", "blocos_2x2_validos": frac_ok,
                 "contradicoes_costura": contra / 2000,
                 **resumo_grande(ts, 4, 4, m, ref[(ts_n, "4x4")])}
            r["taxa_validos_final"] = len(m) / 2000
            hw.append(r)
    json.dump({"grandes": grandes, "hwfc": hw}, open("results/exp06_hwfc.json", "w"), indent=1, ensure_ascii=False)
    print("M3:"); [print(" ", r["tileset"], r["grid"], r["metodo"], round(r["taxa_validos"], 3)) for r in linhas]
    print("Grandes:"); [print(" ", r["tileset"], r["grid"], r["metodo"], round(r["taxa_validos"], 4), r["mapas_unicos_validos"]) for r in grandes]
    print("HWFC:"); [print(" ", r["tileset"], r["metodo"], "blocos ok", round(r["blocos_2x2_validos"], 3), "contra", r["contradicoes_costura"], "válidos", round(r["taxa_validos_final"], 3), "únicos", r["mapas_unicos_validos"], "tvdERA", round(r["tvd_era_ref"], 3)) for r in hw]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["submit", "fetch", "analisar"])
    ap.add_argument("--backend", default="ibm_kingston"); ap.add_argument("--shots", type=int, default=1000)
    a = ap.parse_args(); os.makedirs("results", exist_ok=True)
    {"submit": submit, "fetch": fetch, "analisar": analisar}[a.cmd](a)
