"""Exp. 21: QWFC com domínios pré-propagados (ideia vinda do protótipo em Unity).

Cenários com casas obrigatórias no conjunto costa (Mar-Costa-Terra-Montanha):
  ilha     : toda a borda é Mar
  litoral  : a última coluna é Mar (o lado que a ordem fixa visita por último)
  pico     : a casa do centro é Montanha
Geradores comparados (todos sem ruído, pela distribuição que o circuito ideal prepara):
  fixa       : ordem fixa; cada casa respeita só a própria restrição e as vizinhas da esquerda e de cima
  fixa_pre   : igual, mas com os domínios podados uma vez por propagação (AC-3) antes do sorteio
  cwfc       : WFC clássico com propagação e reinício (referência)
Depois, no 3x3, monta os circuitos de 'fixa' e 'fixa_pre', conta as portas e roda no simulador com ruído (FakeTorino).
    python exp21_pre_propagado.py
"""
import json, math, time
import numpy as np
from tiles import TILESETS
from core import NONE, is_valid
from cwfc import _propagate
import qwfc

SEED, N_AMOSTRAS = 2026, 20000
MAR, COSTA, TERRA, MONT = 0, 1, 2, 3


def dominios(cenario, R, C, n=4):
    d = np.ones((R, C, n), dtype=bool)
    def fixa(i, j, t): d[i, j] = False; d[i, j, t] = True
    if cenario == "ilha":
        for i in range(R):
            for j in range(C):
                if i in (0, R - 1) or j in (0, C - 1): fixa(i, j, MAR)
    elif cenario == "litoral":
        for i in range(R): fixa(i, C - 1, MAR)
    elif cenario == "pico":
        fixa(R // 2, C // 2, MONT)
    return d


def pre_propagar(ts, d):
    d = d.copy(); R, C, _ = d.shape
    ok = _propagate(ts, d, R, C, [(i, j) for i in range(R) for j in range(C)])
    return d if ok else None


def cond_dom(ts, left, top, dom):
    """Distribuição da casa dada a vizinha da esquerda, a de cima e o domínio da própria casa.
    Se nada serve, sorteia no domínio da casa (a restrição dela é sempre respeitada) e o mapa sai inválido."""
    ok = dom.copy()
    if left != NONE: ok &= ts.H[left].astype(bool)
    if top != NONE: ok &= ts.V[top].astype(bool)
    if not ok.any():
        p = ts.weights * dom; return p / p.sum()
    p = ts.weights * ok; return p / p.sum()


def amostra_fixa(ts, d, rng):
    R, C, _ = d.shape; g = np.full((R, C), NONE, dtype=int)
    for i in range(R):
        for j in range(C):
            p = cond_dom(ts, g[i, j - 1] if j > 0 else NONE, g[i - 1, j] if i > 0 else NONE, d[i, j])
            g[i, j] = rng.choice(ts.n, p=p)
    return g


def amostra_cwfc(ts, d, rng, max_restarts=1000):
    """CWFC (menor entropia, propagação e reinício, como cwfc.wfc) começando dos domínios com as casas obrigatórias."""
    from cwfc import _pick_cell
    R, C, _ = d.shape
    for _ in range(max_restarts):
        dom = d.copy()
        if not _propagate(ts, dom, R, C, [(i, j) for i in range(R) for j in range(C)]): continue
        while True:
            cell = _pick_cell(ts, dom, rng)
            if cell is None: return dom.argmax(axis=2)
            i, j = cell; w = ts.weights * dom[i, j]; t = rng.choice(ts.n, p=w / w.sum())
            dom[i, j] = False; dom[i, j, t] = True
            if not _propagate(ts, dom, R, C, [(i, j)]): break
    return dom.argmax(axis=2)


def circuito_dom(ts, d):
    """Mesmo circuito do qwfc.build_circuit (4 peças), com a distribuição de cada casa restrita ao seu domínio."""
    from qiskit import QuantumCircuit
    from qiskit.circuit.library import UCRYGate
    R, C, _ = d.shape; nq = 2 * R * C; qc = QuantumCircuit(nq, nq)
    q = lambda i, j: (2 * (i * C + j), 2 * (i * C + j) + 1)
    for i in range(R):
        for j in range(C):
            lo, hi = q(i, j); nbrs = []
            if j > 0: nbrs.append(("left", q(i, j - 1)))
            if i > 0: nbrs.append(("top", q(i - 1, j)))
            ctrl = [b for _, (l, h) in nbrs for b in (l, h)]; na = 2 ** len(ctrl)
            a_hi, a_lo0, a_lo1 = np.zeros(na), np.zeros(na), np.zeros(na)
            for s in range(na):
                v = {"left": NONE, "top": NONE}
                for k, (nm, _) in enumerate(nbrs): v[nm] = ((s >> (2 * k)) & 1) | (((s >> (2 * k + 1)) & 1) << 1)
                a_hi[s], a_lo0[s], a_lo1[s] = qwfc._cell_angles(cond_dom(ts, v["left"], v["top"], d[i, j]))
            if ctrl:
                qc.append(UCRYGate(list(a_hi)), [hi] + ctrl); qc.append(UCRYGate(list(a_lo0) + list(a_lo1)), [lo] + ctrl + [hi])
            else:
                qc.ry(a_hi[0], hi); qc.cry(a_lo1[0], hi, lo); qc.x(hi); qc.cry(a_lo0[0], hi, lo); qc.x(hi)
    qc.measure(range(nq), range(nq)); return qc


def wilson(k, n, z=1.959964):
    p = k / n; dd = 1 + z * z / n; c = (p + z * z / (2 * n)) / dd; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / dd
    return c - h, c + h


if __name__ == "__main__":
    ts = TILESETS["costa"](); rng = np.random.default_rng(SEED); out = {"ideal": [], "ruido": []}
    print("== Parte 1: validade sem ruído (amostras do gerador que o circuito ideal prepara) ==", flush=True)
    for cen in ("ilha", "litoral", "pico"):
        for L in (3, 4, 5, 6, 8):
            d0 = dominios(cen, L, L); dp = pre_propagar(ts, d0)
            n_cw = 300 if L <= 6 else 100
            v_fixa = np.mean([is_valid(amostra_fixa(ts, d0, rng), ts) for _ in range(N_AMOSTRAS)])
            v_pre = np.mean([is_valid(amostra_fixa(ts, dp, rng), ts) for _ in range(N_AMOSTRAS)])
            v_cw = np.mean([is_valid(amostra_cwfc(ts, d0, rng), ts) for _ in range(n_cw)])
            livres0 = int(d0.sum()); livres_p = int(dp.sum())
            r = {"cenario": cen, "lado": L, "fixa": float(v_fixa), "fixa_pre": float(v_pre), "cwfc": float(v_cw),
                 "amostras": N_AMOSTRAS, "amostras_cwfc": n_cw, "opcoes_antes": livres0, "opcoes_depois": livres_p}
            out["ideal"].append(r)
            print(f"{cen:8s} {L}x{L}: fixa {v_fixa:.3f} | fixa pré-propagada {v_pre:.3f} | CWFC {v_cw:.3f}  (opções por casa somadas: {livres0} -> {livres_p})", flush=True)
    print("== Parte 2: circuito 3x3 no simulador com ruído (FakeTorino) ==", flush=True)
    from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
    from qiskit_ibm_runtime.fake_provider import FakeTorino
    from qiskit_aer import AerSimulator
    be = FakeTorino(); sim = AerSimulator.from_backend(be); pm = generate_preset_pass_manager(backend=be, optimization_level=3, seed_transpiler=SEED)
    for cen in ("litoral", "pico", "ilha"):
        d0 = dominios(cen, 3, 3); dp = pre_propagar(ts, d0)
        for nome, d in (("fixa", d0), ("fixa_pre", dp)):
            qc = circuito_dom(ts, d); tq = pm.run(qc)
            g2 = sum(int(v) for k, v in tq.count_ops().items() if k in ("cz", "cx", "ecr", "swap"))
            from qiskit.quantum_info import Statevector
            pr = Statevector.from_instruction(qc.remove_final_measurements(inplace=False)).probabilities_dict()
            v_ideal = sum(p for b, p in pr.items() if is_valid(qwfc.bitstring_to_grid(b, 3, 3), ts))
            t0 = time.time(); sh = 1000
            cnt = sim.run(tq, shots=sh, seed_simulator=SEED).result().get_counts()
            k = sum(n * is_valid(qwfc.bitstring_to_grid(b.replace(" ", ""), 3, 3), ts) for b, n in cnt.items()); lo, hi = wilson(k, sh)
            r = {"cenario": cen, "versao": nome, "portas_2q": g2, "valido_ideal": float(v_ideal), "medicoes": sh, "validos": k, "taxa": k / sh, "ic95": [lo, hi]}
            out["ruido"].append(r)
            print(f"{cen:8s} 3x3 {nome:9s} portas={g2:4d} ideal={v_ideal:.3f} com ruído={k/sh:.3f} [{lo:.3f},{hi:.3f}] ({time.time()-t0:.0f}s)", flush=True)
    json.dump(out, open("results/exp21_pre_propagado.json", "w"), indent=1)
