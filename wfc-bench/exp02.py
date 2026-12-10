"""Experimento 2: QWFC com backends IBM falsos (ruído calibrado + acoplamento heavy-hex).

Responde ao passo 1 pendente do Experimento 1: o ruído despolarizante genérico, sem mapa de
acoplamento, subestima o custo real. Aqui o circuito é transpilado para o backend (portas nativas
ECR ou CZ, roteamento com SWAPs) e simulado com o modelo de ruído calibrado do próprio backend.

Para cada backend, tileset e grid:
  - "ideal roteado": mesmo circuito transpilado, sem ruído (confere que o roteamento não muda a distribuição);
  - "ruído do backend": modelo de ruído completo do backend falso.
Intervalo de confiança de 95% (Wilson) para a taxa de mapas válidos.

Uso: python exp02.py [--shots 2000] [--backends FakeTorino FakeSherbrooke] [--grids 2x2 2x3 3x3]
"""
import argparse, csv, json, math, time
import numpy as np
from qiskit import transpile
from qiskit_aer import AerSimulator
from qiskit_ibm_runtime import fake_provider

from tiles import TILESETS
from core import is_valid, exact_target, exact_sequential, tvd, empirical, map_key
from exp01 import summarize
import qwfc


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def two_q_ops(ops):
    return {k: int(v) for k, v in ops.items() if k in ("cx", "ecr", "cz", "swap")}


def run(args):
    rows = []
    for bname in args.backends:
        backend = getattr(fake_provider, bname)()
        noisy = AerSimulator.from_backend(backend, seed_simulator=args.seed)
        ideal = AerSimulator(seed_simulator=args.seed)
        for tsname in args.tilesets:
            ts = TILESETS[tsname]()
            for g in args.grids:
                R, C = map(int, g.split("x"))
                target = exact_target(ts, R, C) if R * C <= 12 else None
                qexact = exact_sequential(ts, R, C) if R * C <= 12 else None
                qc = qwfc.build_circuit(ts, R, C)
                t0 = time.perf_counter()
                tqc = transpile(qc, backend=backend, optimization_level=args.opt, seed_transpiler=args.seed)
                t_tr = time.perf_counter() - t0
                ops = tqc.count_ops()
                q2 = two_q_ops(ops)
                n2q = sum(q2.values())
                used = sorted({tqc.find_bit(q).index for inst in tqc.data for q in inst.qubits})
                common = {"backend": bname, "qubits_logicos": qc.num_qubits, "qubits_fisicos_usados": len(used),
                          "portas_2q": n2q, "portas_2q_tipo": "+".join(sorted(q2)),
                          "profundidade": tqc.depth(),
                          "profundidade_2q": tqc.depth(lambda i: i.operation.num_qubits == 2),
                          "tempo_transpilacao_ms": 1e3 * t_tr}
                for label, sim in [("ideal roteado", ideal), ("ruído do backend", noisy)]:
                    t0 = time.perf_counter()
                    counts = sim.run(tqc, shots=args.shots).result().get_counts()
                    t_sim = time.perf_counter() - t0
                    maps = []
                    for bits, c in counts.items():
                        maps += [map_key(qwfc.bitstring_to_grid(bits.replace(" ", ""), R, C))] * c
                    r, valid = summarize(f"QWFC {label}", ts, R, C, maps, {}, target, qexact)
                    lo, hi = wilson(len(valid), len(maps))
                    r.update(common)
                    r.update({"ic95_validos_inf": lo, "ic95_validos_sup": hi,
                              "tempo_simulacao_ms": 1e3 * t_sim, "tempo_sim_por_mapa_ms": 1e3 * t_sim / args.shots})
                    rows.append(r)
                    print(f"{bname} {tsname} {g} {label}: válidos {r['taxa_validos']:.3f} "
                          f"[{lo:.3f}, {hi:.3f}] 2q={n2q} prof={tqc.depth()} t={t_sim:.1f}s", flush=True)
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--backends", nargs="+", default=["FakeTorino", "FakeSherbrooke"])
    ap.add_argument("--tilesets", nargs="+", default=["costa", "direcional"])
    ap.add_argument("--grids", nargs="+", default=["2x2", "2x3", "3x3"])
    ap.add_argument("--shots", type=int, default=2000)
    ap.add_argument("--opt", type=int, default=3)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    rows = run(a)
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(f"{a.out}/exp02.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    json.dump(rows, open(f"{a.out}/exp02.json", "w"), indent=1, ensure_ascii=False)
    print("ok")
