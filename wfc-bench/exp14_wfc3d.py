"""Exp. 14: WFC em 3D (voxels estilo Minecraft, conjunto mundo8) no simulador.

1) QWFC 3D ideal: circuito com Ry uniformemente controladas (vizinhos esquerda, trás, embaixo),
   comparado à distribuição exata do gerador sequencial (gêmeo clássico) em 3x1x2 e 3x2x2.
2) Validade do gerador sequencial (= QWFC ideal) e do CWFC com propagação, por tamanho.
3) Portas de 2 qubits após transpilar para FakeFez e previsão de validade no chip (modelo do Exp. 12).
4) Mundos para a cena 3D (results/exp14_mundos.json).
"""
import json, time, sys
import numpy as np
import wfc3d as w

ts = w.mundo8()
OUT = {"tileset": list(ts.names), "pesos": ts.weights.tolist()}
eps = json.load(open("results/exp12_modelo_ruido.json"))["modelo2"]
EPS = {"costa": eps["costa"]["eps"], "direcional": eps["direcional"]["eps"]}


def qwfc_ideal():
    from qiskit import transpile
    from qiskit_aer import AerSimulator
    from qiskit_ibm_runtime.fake_provider import FakeFez
    res = []
    for dims in [(3, 1, 2), (3, 2, 2)]:
        t = time.time()
        ex = w.distribuicao_sequencial_exata(ts, *dims)
        vi = sum(p for m, p in ex.items() if w.valido(np.array(m).reshape(dims), ts))
        qc = w.circuito_qwfc3d(ts, *dims)
        meth = "statevector" if qc.num_qubits <= 26 else "matrix_product_state"
        sim = AerSimulator(method=meth)
        r = sim.run(transpile(qc, sim, optimization_level=1), shots=4000, seed_simulator=11).result().get_counts()
        emp = {}
        for b, c in r.items():
            k = tuple(w.bits_para_grid(b.replace(" ", ""), *dims).ravel()); emp[k] = emp.get(k, 0) + c / 4000
        tvd = 0.5 * sum(abs(emp.get(k, 0) - ex.get(k, 0)) for k in set(emp) | set(ex))
        vq = sum(c for k, c in emp.items() if w.valido(np.array(k).reshape(dims), ts))
        ks = list(ex); ps = np.array([ex[k] for k in ks]); rng = np.random.default_rng(3)
        e2 = np.bincount(rng.choice(len(ks), size=4000, p=ps / ps.sum()), minlength=len(ks)) / 4000
        tvd_ref = 0.5 * np.abs(e2 - ps).sum()
        # portas de 2 qubits no chip (FakeFez, heavy-hex), 3 sementes do transpilador
        G = []
        for sd in range(3):
            tq = transpile(qc, FakeFez(), optimization_level=3, seed_transpiler=sd)
            G.append(int(sum(v for k, v in tq.count_ops().items() if k in ("cz", "ecr", "cx"))))
        g = int(np.mean(G))
        prev = {k: vi * float(np.exp(-e * g)) for k, e in EPS.items()}
        d = dict(dims=dims, qubits=qc.num_qubits, metodo=meth, mapas_possiveis=len(ex), v_ideal=vi, v_qwfc=vq,
                 tvd=tvd, tvd_amostragem=tvd_ref, portas2q_fez=G, v_chip_previsto=prev, seg=round(time.time() - t, 1))
        print(d, flush=True); res.append(d)
    return res


def escala():
    res = []
    for dims, ns, nc in [((3, 3, 3), 2000, 200), ((4, 4, 4), 2000, 200), ((4, 6, 6), 1000, 100), ((6, 8, 8), 1000, 100),
                         ((8, 12, 12), 300, 30), ((10, 16, 16), 200, 20)]:
        rng = np.random.default_rng(1000)
        vs = np.mean([w.valido(w.sequencial3d(ts, *dims, rng), ts) for _ in range(ns)])
        t = time.time(); ok = 0; rein = []
        for i in range(nc):
            g, st = w.cwfc3d(ts, *dims, np.random.default_rng(i * 100003))
            ok += (g is not None and w.valido(g, ts)); rein.append(st["reinicios"])
        dt = (time.time() - t) / nc
        d = dict(dims=dims, celulas=int(np.prod(dims)), n_seq=ns, v_seq=float(vs), n_cwfc=nc, v_cwfc=ok / nc,
                 reinicios_medios=float(np.mean(rein)), seg_por_mundo=dt)
        print(d, flush=True); res.append(d)
    return res


def conflitos(g):
    """casas envolvidas em alguma adjacência proibida (para destacar na cena)."""
    Z, Y, X = g.shape; bad = np.zeros(g.shape, bool)
    m = ~ts.H[g[:, :, :-1], g[:, :, 1:]].astype(bool); bad[:, :, :-1] |= m; bad[:, :, 1:] |= m
    m = ~ts.H[g[:, :-1, :], g[:, 1:, :]].astype(bool); bad[:, :-1, :] |= m; bad[:, 1:, :] |= m
    m = ~ts.U[g[:-1], g[1:]].astype(bool); bad[:-1] |= m; bad[1:] |= m
    return bad


def mundos():
    dims = (10, 20, 20); out = []
    for sd in (1, 7, 42):
        g, _ = w.cwfc3d(ts, *dims, np.random.default_rng(sd))
        out.append(dict(nome=f"Clássico (CWFC), semente {sd}", tipo="cwfc", dims=dims,
                        dados="".join(map(str, g.ravel())), conflitos=[]))
    rng = np.random.default_rng(5); g = w.sequencial3d(ts, *dims, rng); bad = conflitos(g)
    out.append(dict(nome="QWFC ideal (ordem fixa)", tipo="seq", dims=dims, dados="".join(map(str, g.ravel())),
                    conflitos=[int(i) for i in np.flatnonzero(bad)]))
    print("conflitos no mundo sequencial:", int(bad.sum()))
    return out


if __name__ == "__main__":
    OUT["mundos"] = mundos()
    json.dump(OUT["mundos"], open("results/exp14_mundos.json", "w"))
    OUT["escala"] = escala()
    OUT["qwfc_ideal"] = qwfc_ideal()
    OUT["eps"] = EPS
    json.dump({k: v for k, v in OUT.items() if k != "mundos"}, open("results/exp14_wfc3d.json", "w"), indent=1, default=float)
    print("ok")
