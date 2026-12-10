"""Experimento 1: CWFC x QWFC em grids pequenos.

H1: em simulador ideal, o QWFC reproduz a distribuição do seu gêmeo clássico
    e como ela se compara à distribuição-alvo e ao WFC clássico.
H2: com ruído, a taxa de mapas válidos cai conforme o grid cresce.
Ablação: QWFC sem emaranhamento (sem portas controladas).

Uso: python exp01.py [--rapido]
"""
import argparse, json, time, csv
import numpy as np
from qiskit import transpile
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, depolarizing_error, ReadoutError

from tiles import TILESETS
from core import is_valid, exact_target, exact_sequential, tvd, empirical, era_features, map_key
import cwfc, qwfc

BASIS = ["cx", "rz", "sx", "x"]


def noise_model(p2):
    nm = NoiseModel()
    nm.add_all_qubit_quantum_error(depolarizing_error(p2 / 10, 1), ["rz", "sx", "x"])
    nm.add_all_qubit_quantum_error(depolarizing_error(p2, 2), ["cx"])
    pr = p2  # erro de leitura da mesma ordem do erro de 2 qubits
    nm.add_all_qubit_readout_error(ReadoutError([[1 - pr, pr], [pr, 1 - pr]]))
    return nm


def era_hist(pairs_with_weights, bins=6):
    """Histograma 2D normalizado das métricas ERA, como dict célula->massa."""
    h = {}
    for (d, het), w in pairs_with_weights:
        k = (min(int(d * bins), bins - 1), min(int(het * bins), bins - 1))
        h[k] = h.get(k, 0.0) + w
    s = sum(h.values())
    return {k: v / s for k, v in h.items()} if s else {}


def summarize(name, ts, R, C, maps, extra, target, qexact):
    valid = [m for m in maps if is_valid(np.array(m).reshape(R, C), ts)]
    row = {"tileset": ts.name, "grid": f"{R}x{C}", "metodo": name, "amostras": len(maps),
           "taxa_validos": len(valid) / len(maps) if maps else float("nan"),
           "mapas_unicos_validos": len(set(valid))}
    if target is not None:
        row["cobertura"] = len(set(valid)) / len(target)
        row["tvd_alvo"] = tvd(empirical(valid), target) if valid else float("nan")
        row["tvd_qwfc_exato"] = tvd(empirical(maps), qexact)
        hv = era_hist([(era_features(np.array(m).reshape(R, C), ts), 1.0) for m in valid])
        ht = era_hist([(era_features(np.array(m).reshape(R, C), ts), p) for m, p in target.items()])
        row["tvd_era_alvo"] = tvd(hv, ht) if valid else float("nan")
    row.update(extra)
    return row, valid


def run(args):
    rng = np.random.default_rng(args.seed)
    N = args.amostras
    grids = [(2, 2), (2, 3), (3, 3), (3, 4)] + ([] if args.rapido else [(4, 4)])
    noisy_grids = {(2, 2), (2, 3), (3, 3)}
    rows, era_points = [], {}
    for tsname in ["costa", "direcional"]:
        ts = TILESETS[tsname]()
        for R, C in grids:
            exact_ok = R * C <= 12
            target = exact_target(ts, R, C) if exact_ok else None
            qexact = exact_sequential(ts, R, C) if exact_ok else None
            print(f"== {tsname} {R}x{C}", flush=True)

            # --- referência: amostras da própria distribuição-alvo (piso de ruído amostral)
            if target is not None:
                keys = list(target); p = np.array([target[k] for k in keys])
                idx = rng.choice(len(keys), size=N, p=p)
                maps = [keys[i] for i in idx]
                r, v = summarize("alvo (referência)", ts, R, C, maps, {}, target, qexact)
                rows.append(r); era_points[(tsname, R, C, r["metodo"])] = v

            # --- clássicos
            for name, fn in [("CWFC sequencial", lambda: cwfc.sequential(ts, R, C, rng)),
                             ("CWFC restart", lambda: cwfc.wfc(ts, R, C, rng, backtrack=False)),
                             ("CWFC backtracking", lambda: cwfc.wfc(ts, R, C, rng, backtrack=True))]:
                maps, cs, bts, rst = [], 0, 0, 0
                t0 = time.perf_counter()
                for _ in range(N):
                    g, st = fn()
                    if g is not None:
                        maps.append(map_key(g))
                    cs += st.get("contradictions", 0); bts += st.get("backtracks", 0); rst += st.get("restarts", 0)
                dt = time.perf_counter() - t0
                r, v = summarize(name, ts, R, C, maps, {
                    "tempo_por_mapa_ms": 1e3 * dt / N, "contradicoes_por_mapa": cs / N,
                    "backtracks_por_mapa": bts / N, "restarts_por_mapa": rst / N}, target, qexact)
                rows.append(r); era_points[(tsname, R, C, name)] = v
                print("  ", name, f"{r['taxa_validos']:.3f}", flush=True)

            # --- quânticos
            configs = [("QWFC ideal", True, None), ("QWFC sem emaranhamento", False, None)]
            if (R, C) in noisy_grids:
                configs += [(f"QWFC ruído p2={p:g}", True, p) for p in args.ruido]
            for name, ent, p2 in configs:
                t0 = time.perf_counter(); qc = qwfc.build_circuit(ts, R, C, entangle=ent)
                t_build = time.perf_counter() - t0
                t0 = time.perf_counter(); tqc = transpile(qc, basis_gates=BASIS, optimization_level=1, seed_transpiler=args.seed)
                t_tr = time.perf_counter() - t0
                method = "matrix_product_state" if qc.num_qubits > 26 else "statevector"
                sim = AerSimulator(method=method, noise_model=noise_model(p2) if p2 else None, seed_simulator=args.seed)
                shots = N if p2 is None else args.shots_ruido
                t0 = time.perf_counter(); counts = sim.run(tqc, shots=shots).result().get_counts()
                t_sim = time.perf_counter() - t0
                maps = []
                for bits, c in counts.items():
                    maps += [map_key(qwfc.bitstring_to_grid(bits.replace(" ", ""), R, C))] * c
                ops = tqc.count_ops()
                r, v = summarize(name, ts, R, C, maps, {
                    "qubits": tqc.num_qubits, "profundidade": tqc.depth(), "cx": int(ops.get("cx", 0)),
                    "portas_1q": int(sum(v for k, v in ops.items() if k in ("rz", "sx", "x"))),
                    "tempo_construcao_ms": 1e3 * t_build, "tempo_transpilacao_ms": 1e3 * t_tr,
                    "tempo_simulacao_ms": 1e3 * t_sim, "tempo_por_mapa_ms": 1e3 * (t_build + t_tr + t_sim) / shots,
                    "metodo_simulador": method}, target, qexact)
                rows.append(r); era_points[(tsname, R, C, name)] = v
                print("  ", name, f"{r['taxa_validos']:.3f}", f"{t_sim:.1f}s", flush=True)
    return rows, era_points


def figures(rows, era_points, out):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ts = {n: f() for n, f in TILESETS.items()}
    # Figura 1: taxa de válidos x ruído x grid (H2)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
    for ax, tsn in zip(axes, ["costa", "direcional"]):
        for grid in ["2x2", "2x3", "3x3"]:
            xs, ys = [], []
            for r in rows:
                if r["tileset"] == tsn and r["grid"] == grid and r["metodo"].startswith("QWFC") and "sem" not in r["metodo"]:
                    p = 0.0 if r["metodo"] == "QWFC ideal" else float(r["metodo"].split("=")[1])
                    xs.append(p); ys.append(r["taxa_validos"])
            o = np.argsort(xs); ax.plot(np.array(xs)[o], np.array(ys)[o], marker="o", label=grid)
        ax.set_title(f"tileset {tsn}"); ax.set_xlabel("erro de porta de 2 qubits (p2)"); ax.grid(alpha=.3)
    axes[0].set_ylabel("taxa de mapas válidos"); axes[0].legend(title="grid")
    fig.tight_layout(); fig.savefig(f"{out}/fig_h2_validos_ruido.png", dpi=150); plt.close(fig)

    # Figura 2: ERA (densidade x heterogeneidade) em 3x3
    methods = ["alvo (referência)", "CWFC backtracking", "CWFC sequencial", "QWFC ideal",
               "QWFC ruído p2=0.01", "QWFC sem emaranhamento"]
    fig, axes = plt.subplots(2, len(methods), figsize=(3 * len(methods), 6))
    for row_i, tsn in enumerate(["costa", "direcional"]):
        for col, m in enumerate(methods):
            ax = axes[row_i, col]
            pts = era_points.get((tsn, 3, 3, m), [])
            f = np.array([era_features(np.array(p).reshape(3, 3), ts[tsn]) for p in pts]) if pts else np.zeros((0, 2))
            ax.hist2d(f[:, 0] if len(f) else [], f[:, 1] if len(f) else [], bins=[np.linspace(0, 1, 11)] * 2, cmap="viridis")
            ax.set_title(f"{m}\n({tsn})", fontsize=8)
            if row_i == 1: ax.set_xlabel("densidade")
            if col == 0: ax.set_ylabel("heterogeneidade")
    fig.tight_layout(); fig.savefig(f"{out}/fig_era_3x3.png", dpi=150); plt.close(fig)

    # Figura 3: custo do circuito por tamanho de grid
    fig, ax = plt.subplots(figsize=(5, 3.8))
    for tsn in ["costa", "direcional"]:
        rr = [r for r in rows if r["tileset"] == tsn and r["metodo"] == "QWFC ideal"]
        ax.plot([r["qubits"] for r in rr], [r["cx"] for r in rr], marker="o", label=f"CX ({tsn})")
    ax.set_xlabel("qubits (= 2 x casas)"); ax.set_ylabel("portas CX após transpilação"); ax.grid(alpha=.3); ax.legend()
    fig.tight_layout(); fig.savefig(f"{out}/fig_custo_circuito.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--amostras", type=int, default=5000)
    ap.add_argument("--shots-ruido", type=int, default=1000)
    ap.add_argument("--ruido", type=float, nargs="+", default=[1e-3, 5e-3, 1e-2])
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--rapido", action="store_true")
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    rows, era_points = run(a)
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(f"{a.out}/exp01.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    json.dump(rows, open(f"{a.out}/exp01.json", "w"), indent=1, ensure_ascii=False)
    figures(rows, era_points, a.out)
    print("ok")
