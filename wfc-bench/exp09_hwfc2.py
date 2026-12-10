"""Exp. 9: variantes do HWFC em 4x4.

A  HWFC com filtro completo: só blocos 2x2 válidos, com checagem das bordas (como no Exp. 6).
B  sem filtro de bordas: blocos 2x2 válidos, costurados ao acaso (sem checar vizinhos).
C  sem nenhum filtro: blocos 2x2 como saem do chip (válidos ou não), costurados ao acaso.
D  HWFC condicionado (abordagem híbrida): cada bloco 2x2 é um circuito quântico cuja primeira linha/coluna já recebe, de forma
   clássica, as bordas dos blocos anteriores; nada é descartado. Rodado no simulador ideal e no simulador com ruído do FakeTorino
   (cada bloco depende do anterior, então não cabe num único job do plano gratuito, que não tem sessões).
"""
import json, os, sys, time
import numpy as np
from qiskit import QuantumCircuit
from qiskit.circuit.library import UCRYGate

from tiles import TILESETS
from core import NONE, conditional, is_valid, map_key, era_features, tvd
from exp01 import era_hist
from exp05 import amostrador_seq, blocos_validos
import qwfc

N = int(os.environ.get("N_MAPAS", 2000)); ND = int(os.environ.get("N_COND", 1000))


def pools_chip():
    P = {}  # chip -> tileset -> contagens somadas
    def add(chip, ts, cnt):
        d = P.setdefault(chip, {}).setdefault(ts, {})
        for k, v in cnt.items(): d[k.replace(" ", "")] = d.get(k.replace(" ", ""), 0) + v
    if os.path.exists("results/exp05_counts.json"):
        D = json.load(open("results/exp05_counts.json"))
        for chip, dd in D["antigos"].items():
            for ts in ("costa", "direcional"): add(chip, ts, dd[f"{ts}_2x2"])
        for ts in ("costa", "direcional"): add(D["meta"]["backend"], ts, D["novo"][f"{ts}_2x2"]["counts"])
    if os.path.exists("results/exp07_counts.json"):
        J = json.load(open("results/exp07_counts.json"))
        for jid, j in J.items():
            add(j["backend"], "costa", j["counts"][0]); add(j["backend"], "direcional", j["counts"][1])
    return P


def blocos_brutos(cnt):
    out = []
    for bits, c in cnt.items(): out += [qwfc.bitstring_to_grid(bits, 2, 2)] * c
    return out


def costura(ts, pool, rng, n, filtro_borda):
    mapas, falhas = [], 0
    for _ in range(n):
        G = np.full((4, 4), -1); ok = True
        for bi in range(2):
            for bj in range(2):
                if filtro_borda:
                    cand = None
                    for idx in rng.permutation(len(pool))[:400]:
                        b = pool[idx]
                        if bj and not all(ts.H[G[2 * bi + r, 2 * bj - 1], b[r, 0]] for r in range(2)): continue
                        if bi and not all(ts.V[G[2 * bi - 1, 2 * bj + c], b[0, c]] for c in range(2)): continue
                        cand = b; break
                    if cand is None: ok = False; break
                else:
                    cand = pool[rng.integers(len(pool))]
                G[2 * bi:2 * bi + 2, 2 * bj:2 * bj + 2] = cand
            if not ok: break
        if ok and is_valid(G, ts): mapas.append(map_key(G))
        else: falhas += 1
    return mapas, falhas


def bloco_circuito(ts, L, T):
    """Circuito 2x2 (8 qubits). L=(esq. linha0, esq. linha1), T=(topo col0, topo col1): valores clássicos ou NONE."""
    qc = QuantumCircuit(8, 8); q = lambda k: (2 * k, 2 * k + 1)  # k: 0=a(0,0) 1=b(0,1) 2=c(1,0) 3=d(1,1); (lo, hi)
    viz = {0: (None, None), 1: (0, None), 2: (None, 0), 3: (2, 1)}  # (célula quântica à esquerda, célula quântica acima)
    ext = {0: (L[0], T[0]), 1: (NONE, T[1]), 2: (L[1], NONE), 3: (NONE, NONE)}
    for k in range(4):
        lo, hi = q(k); ql, qt = viz[k]; ctrl, vl = [], ext[k][0]
        names = []
        if ql is not None: ctrl += list(q(ql)); names.append("left")
        if qt is not None: ctrl += list(q(qt)); names.append("top")
        ns = 2 ** len(ctrl); a_hi = np.zeros(ns); a_lo0 = np.zeros(ns); a_lo1 = np.zeros(ns)
        for s in range(ns):
            left, top = ext[k]
            for m, nme in enumerate(names):
                v = ((s >> (2 * m)) & 1) | (((s >> (2 * m + 1)) & 1) << 1)
                if nme == "left": left = v
                else: top = v
            p, _ = conditional(ts, left, top); a_hi[s], a_lo0[s], a_lo1[s] = qwfc._cell_angles(p)
        if ctrl:
            qc.append(UCRYGate(list(a_hi)), [hi] + ctrl); qc.append(UCRYGate(list(a_lo0) + list(a_lo1)), [lo] + ctrl + [hi])
        else:
            qc.ry(a_hi[0], hi); qc.cry(a_lo1[0], hi, lo); qc.x(hi); qc.cry(a_lo0[0], hi, lo); qc.x(hi)
    qc.measure(range(8), range(8)); return qc


def condicionado(ts, n, ruido, rng):
    from qiskit_aer import AerSimulator
    from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
    if ruido:
        from qiskit_ibm_runtime import fake_provider
        be = fake_provider.FakeTorino(); sim = AerSimulator.from_backend(be)
        pm = generate_preset_pass_manager(backend=be, optimization_level=3, seed_transpiler=2026)
    else:
        sim = AerSimulator()
    cache, ncirc, gates, cont = {}, 0, [], [0]
    Gs = [np.full((4, 4), -1) for _ in range(n)]
    for bi in range(2):
        for bj in range(2):
            grupos = {}
            for m, G in enumerate(Gs):
                L = (G[2 * bi, 2 * bj - 1], G[2 * bi + 1, 2 * bj - 1]) if bj else (NONE, NONE)
                T = (G[2 * bi - 1, 2 * bj], G[2 * bi - 1, 2 * bj + 1]) if bi else (NONE, NONE)
                grupos.setdefault((tuple(int(x) for x in L), tuple(int(x) for x in T)), []).append(m)
            for key, idxs in grupos.items():
                if key not in cache:
                    qc = bloco_circuito(ts, *key)
                    if ruido: qc = pm.run(qc); gates.append(sum(v for k_, v in qc.count_ops().items() if k_ in ("cz", "cx", "ecr")))
                    if not ruido:
                        from qiskit import transpile
                        qc = transpile(qc, sim, optimization_level=1)
                    cache[key] = qc
                seed = int(rng.integers(1, 10 ** 6)) * 100003 % (2 ** 31 - 1)
                res = sim.run(cache[key], shots=len(idxs), seed_simulator=seed).result().get_counts()
                amostras = [b.replace(" ", "") for b, c in res.items() for _ in range(c)]; rng.shuffle(amostras)
                for m, bits in zip(idxs, amostras):
                    Gs[m][2 * bi:2 * bi + 2, 2 * bj:2 * bj + 2] = qwfc.bitstring_to_grid(bits, 2, 2)
    maps = [map_key(G) for G in Gs if is_valid(G, ts)]
    return maps, len(cache), (float(np.mean(gates)) if gates else None)


def resumo(ts, maps, total, ref):
    h = era_hist([(era_features(np.array(m).reshape(4, 4), ts), 1.0) for m in maps]) if maps else {}
    return {"taxa_validos": len(maps) / total, "mapas_unicos_validos": len(set(maps)), "tvd_era_ref": tvd(h, ref) if maps else float("nan")}


def main():
    rng = np.random.default_rng(9); P = pools_chip(); out = []
    for tsn in ("costa", "direcional"):
        ts = TILESETS[tsn]()
        ideal = [m for m in amostrador_seq(ts, 4, 4, np.random.default_rng(5), 2000) if is_valid(np.array(m).reshape(4, 4), ts)]
        ref = era_hist([(era_features(np.array(m).reshape(4, 4), ts), 1.0) for m in ideal])
        pools = {"ideal": [np.array(m).reshape(2, 2) for m in amostrador_seq(ts, 2, 2, np.random.default_rng(3), 1000)]}
        pools_val = {"ideal": [g for g in pools["ideal"] if is_valid(g, ts)]}
        for chip, d in P.items():
            pools[chip] = blocos_brutos(d[tsn]); pools_val[chip] = blocos_validos(ts, d[tsn])
        for nome in pools:
            for var, pool, fb in (("A filtro completo", pools_val[nome], True), ("B sem filtro de bordas", pools_val[nome], False), ("C sem nenhum filtro", pools[nome], False)):
                m, f = costura(ts, pool, rng, N, fb)
                r = {"tileset": tsn, "variante": var, "fonte_dos_blocos": nome, "blocos_validos": len(pools_val[nome]) / len(pools[nome]), **resumo(ts, m, N, ref)}
                out.append(r); print(tsn, var, nome, round(r["taxa_validos"], 3), r["mapas_unicos_validos"], flush=True)
        for ruido in (False, True):
            t0 = time.time(); m, nc, g2 = condicionado(ts, ND, ruido, rng)
            r = {"tileset": tsn, "variante": "D condicionado (híbrido)", "fonte_dos_blocos": "FakeTorino (simulado)" if ruido else "simulador ideal", "circuitos_distintos": nc,
                 "portas_2q_por_bloco": g2, **resumo(ts, m, ND, ref)}
            out.append(r); print(tsn, "D", r["fonte_dos_blocos"], round(r["taxa_validos"], 3), r["mapas_unicos_validos"], g2, f"{time.time()-t0:.0f}s", flush=True)
    json.dump(out, open("results/exp09_hwfc2.json", "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
