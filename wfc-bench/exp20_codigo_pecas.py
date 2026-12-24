"""Exp. 20: escolha do código de bits das peças. Mesmo conjunto de regras, só muda qual par de bits representa cada peça.
Compara, no simulador com ruído (FakeTorino), o código usado no artigo com o mais robusto a 1 bit trocado.
    python exp20_codigo_pecas.py
"""
import json, math, time
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit_ibm_runtime.fake_provider import FakeTorino
from qiskit_aer import AerSimulator
from tiles import TILESETS
from core import is_valid
import qwfc
from exp16_lib import melhor_e_pior_codigo, permuta

SEED = 2026


def wilson(k, n, z=1.959964):
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


be = FakeTorino(); sim = AerSimulator.from_backend(be)
pm = generate_preset_pass_manager(backend=be, optimization_level=3, seed_transpiler=SEED)
out = []
for t in ("costa",):
    base = TILESETS[t]()
    for R, C in ((2, 2), (2, 3), (3, 3)):
        rob = melhor_e_pior_codigo(base, R, C); melhor = max(rob, key=rob.get); pior = min(rob, key=rob.get)
        for nome, perm in (("artigo", (0, 1, 2, 3)), ("mais robusto", melhor), ("menos robusto", pior)):
            ts = permuta(base, perm); q = pm.run(qwfc.build_circuit(ts, R, C)); sh = 1000 if R * C <= 6 else 300
            ops = q.count_ops(); g2 = sum(int(v) for k, v in ops.items() if k in ("cz", "cx", "ecr", "swap")); t0 = time.time()
            cnt = sim.run(q, shots=sh, seed_simulator=SEED).result().get_counts()
            k = sum(n * is_valid(qwfc.bitstring_to_grid(b.replace(" ", ""), R, C), ts) for b, n in cnt.items()); lo, hi = wilson(k, sh)
            r = {"tileset": t, "grid": f"{R}x{C}", "codigo": nome, "permutacao": list(perm), "robustez_1bit": rob[tuple(perm)],
                 "portas_2q": g2, "medicoes": sh, "validos": k, "taxa": k / sh, "ic95": [lo, hi]}
            out.append(r)
            print(f"{t} {R}x{C} {nome:13s} perm={perm} robustez={rob[tuple(perm)]:.3f} portas={g2:4d} válidos={k/sh:.3f} [{lo:.3f},{hi:.3f}] ({time.time()-t0:.0f}s)", flush=True)
json.dump(out, open("results/exp20_codigo_pecas.json", "w"), indent=1)
