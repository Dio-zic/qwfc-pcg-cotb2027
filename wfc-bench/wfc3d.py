"""WFC em 3D (voxels, estilo Minecraft): conjunto de peças, CWFC 3D com propagação,
gerador sequencial (gêmeo clássico do QWFC) e circuito QWFC genérico para grids pequenos.

Grid indexado como g[z, y, x]: z = altura (0 = fundo), y = profundidade, x = largura.
Regras:
  H[a, b] = 1 se b pode ficar ao lado de a (mesma altura; simétrica; vale em x e em y);
  U[a, b] = 1 se b pode ficar logo ACIMA de a.
Bordas: a camada de baixo só aceita FUNDO (pedra); a de cima aceita TOPO (aqui, qualquer peça: o mundo é um recorte).
"""
import math, itertools
from dataclasses import dataclass
import numpy as np

NONE = -1


@dataclass(frozen=True)
class Tileset3D:
    name: str
    names: tuple
    weights: np.ndarray
    H: np.ndarray
    U: np.ndarray
    fundo: tuple
    topo: tuple

    @property
    def n(self): return len(self.names)


def mundo8():
    nm = ("Ar", "Grama", "Terra", "Pedra", "Areia", "Água", "Tronco", "Folhas")
    ix = {n: i for i, n in enumerate(nm)}
    # Terra e Pedra nunca encostam em Ar na horizontal: assim o relevo sobe ou desce
    # no máximo um bloco por casa (sem paredões nem torres).
    lado = {"Ar": ["Ar", "Grama", "Areia", "Tronco", "Folhas"],
            "Grama": ["Ar", "Grama", "Terra", "Areia", "Água", "Tronco"],
            "Terra": ["Grama", "Terra", "Pedra", "Areia", "Água"],
            "Pedra": ["Terra", "Pedra", "Areia"],
            "Areia": ["Ar", "Grama", "Terra", "Pedra", "Areia", "Água"],
            "Água": ["Grama", "Terra", "Areia", "Água"],
            "Tronco": ["Ar", "Grama", "Folhas"],
            "Folhas": ["Ar", "Tronco", "Folhas"]}
    # areia é só uma camada na superfície (ou fundo de lago); folhas só sobre tronco ou folhas
    cima = {"Pedra": ["Pedra", "Terra", "Areia"], "Terra": ["Terra", "Grama", "Areia"],
            "Grama": ["Ar", "Tronco"], "Areia": ["Água", "Ar"], "Água": ["Água", "Ar"],
            "Tronco": ["Tronco", "Folhas"], "Folhas": ["Folhas", "Ar"], "Ar": ["Ar"]}
    H = np.zeros((8, 8), np.uint8); U = np.zeros((8, 8), np.uint8)
    for a, l in lado.items():
        for b in l: H[ix[a], ix[b]] = 1; H[ix[b], ix[a]] = 1
    for a, l in cima.items():
        for b in l: U[ix[a], ix[b]] = 1
    w = np.array([3.0, 1.0, 0.8, 1.0, 0.5, 0.8, 0.1, 0.2])
    return Tileset3D("mundo8", nm, w, H, U, (ix["Pedra"],), tuple(range(8)))


TILESETS3D = {"mundo8": mundo8}


def dominio_inicial(ts, Z, Y, X):
    dom = np.ones((Z, Y, X, ts.n), bool)
    m = np.zeros(ts.n, bool); m[list(ts.fundo)] = True; dom[0] &= m
    m = np.zeros(ts.n, bool); m[list(ts.topo)] = True; dom[Z - 1] &= m
    return dom


def valido(g, ts):
    g = np.asarray(g); Z, Y, X = g.shape
    ok = True
    if X > 1: ok &= ts.H[g[:, :, :-1], g[:, :, 1:]].all()
    if Y > 1: ok &= ts.H[g[:, :-1, :], g[:, 1:, :]].all()
    if Z > 1: ok &= ts.U[g[:-1], g[1:]].all()
    ok &= np.isin(g[0], ts.fundo).all() and np.isin(g[Z - 1], ts.topo).all()
    return bool(ok)


# ---------------- CWFC 3D (menor entropia + propagação AC-3 em 6 direções, com reinício) -------------
def _viz(Z, Y, X, z, y, x):
    if x + 1 < X: yield z, y, x + 1, "H", False
    if x > 0: yield z, y, x - 1, "H", True
    if y + 1 < Y: yield z, y + 1, x, "H", False
    if y > 0: yield z, y - 1, x, "H", True
    if z + 1 < Z: yield z + 1, y, x, "U", False
    if z > 0: yield z - 1, y, x, "U", True


def _propaga(ts, dom, pilha):
    Z, Y, X, _ = dom.shape
    while pilha:
        z, y, x = pilha.pop(); aqui = dom[z, y, x]
        for vz, vy, vx, d, rev in _viz(Z, Y, X, z, y, x):
            M = ts.H if d == "H" else ts.U
            sup = (M[aqui].any(axis=0) if not rev else M[:, aqui].any(axis=1)).astype(bool)
            novo = dom[vz, vy, vx] & sup
            if not novo.any(): return False
            if (novo != dom[vz, vy, vx]).any():
                dom[vz, vy, vx] = novo; pilha.append((vz, vy, vx))
    return True


def cwfc3d(ts, Z, Y, X, rng, max_reinicios=500):
    st = {"reinicios": 0}
    logw = np.log(ts.weights)
    for _ in range(max_reinicios):
        dom = dominio_inicial(ts, Z, Y, X)
        todas = [(z, y, x) for z in range(Z) for y in range(Y) for x in range(X)]
        if not _propaga(ts, dom, list(todas)):
            return None, st
        falhou = False
        while True:
            k = dom.sum(axis=3)
            aberto = k > 1
            if not aberto.any():
                return dom.argmax(axis=3), st
            w = dom * ts.weights; p = w / w.sum(axis=3, keepdims=True)
            with np.errstate(divide="ignore", invalid="ignore"):
                h = -(np.where(p > 0, p * np.log(p), 0)).sum(axis=3)
            h = np.where(aberto, h + 1e-6 * rng.random(h.shape), np.inf)
            z, y, x = np.unravel_index(np.argmin(h), h.shape)
            ww = ts.weights * dom[z, y, x]
            t = rng.choice(ts.n, p=ww / ww.sum())
            dom[z, y, x] = False; dom[z, y, x, t] = True
            if not _propaga(ts, dom, [(z, y, x)]):
                falhou = True; break
        st["reinicios"] += 1
    return None, st


# ---------------- gerador sequencial (ordem fixa) = gêmeo clássico do QWFC -------------
def ordem(Z, Y, X):
    return [(z, y, x) for z in range(Z) for y in range(Y) for x in range(X)]


def vizinhos_anteriores(z, y, x):
    """esquerda (x-1), trás (y-1), embaixo (z-1)."""
    out = []
    if x > 0: out.append(("esq", (z, y, x - 1)))
    if y > 0: out.append(("tras", (z, y - 1, x)))
    if z > 0: out.append(("baixo", (z - 1, y, x)))
    return out


def condicional(ts, Z, z, vals):
    perm = np.ones(ts.n, bool)
    if z == 0: m = np.zeros(ts.n, bool); m[list(ts.fundo)] = True; perm &= m
    if z == Z - 1: m = np.zeros(ts.n, bool); m[list(ts.topo)] = True; perm &= m
    for nome, v in vals.items():
        if v == NONE: continue
        perm &= (ts.H[v] if nome in ("esq", "tras") else ts.U[v]).astype(bool)
    if not perm.any():
        return np.full(ts.n, 1.0 / ts.n), True
    p = ts.weights * perm
    return p / p.sum(), False


def sequencial3d(ts, Z, Y, X, rng):
    g = np.full((Z, Y, X), NONE, int)
    for z, y, x in ordem(Z, Y, X):
        vals = {n: g[c] for n, c in vizinhos_anteriores(z, y, x)}
        p, _ = condicional(ts, Z, z, vals)
        g[z, y, x] = rng.choice(ts.n, p=p)
    return g


def distribuicao_sequencial_exata(ts, Z, Y, X):
    """Distribuição exata do gerador sequencial (mapa -> prob), por enumeração das ramificações."""
    cel = ordem(Z, Y, X); pos = {c: i for i, c in enumerate(cel)}
    out = {}
    def rec(k, g, pr):
        if pr == 0: return
        if k == len(cel): out[tuple(g)] = out.get(tuple(g), 0) + pr; return
        z, y, x = cel[k]
        vals = {n: g[pos[c]] for n, c in vizinhos_anteriores(z, y, x)}
        p, _ = condicional(ts, Z, z, vals)
        for t in np.nonzero(p)[0]:
            g.append(int(t)); rec(k + 1, g, pr * p[t]); g.pop()
    rec(0, [], 1.0)
    return out


# ---------------- QWFC 3D: circuito com rotações Ry uniformemente controladas -------------
def circuito_qwfc3d(ts, Z, Y, X, medir=True):
    from qiskit import QuantumCircuit
    from qiskit.circuit.library import UCRYGate
    b = max(1, math.ceil(math.log2(ts.n)))
    cel = ordem(Z, Y, X); pos = {c: i for i, c in enumerate(cel)}
    nq = b * len(cel)
    qc = QuantumCircuit(nq, nq if medir else 0)
    qs = lambda c: [b * pos[c] + k for k in range(b)]  # LSB primeiro
    for c in cel:
        z, y, x = c
        viz = vizinhos_anteriores(z, y, x)
        ctrl = [q for _, cv in viz for q in qs(cv)]
        alvo = qs(c)
        # bits da própria casa, do mais significativo para o menos
        for k in range(b - 1, -1, -1):
            proprios = alvo[k + 1:]  # bits mais altos já preparados
            controles = ctrl + proprios
            angs = []
            for s in range(2 ** len(controles)):
                vals = {}
                for i, (nome, _) in enumerate(viz):
                    v = 0
                    for j in range(b): v |= ((s >> (b * i + j)) & 1) << j
                    vals[nome] = v if v < ts.n else None
                alto = 0
                for j, _ in enumerate(proprios): alto |= ((s >> (len(ctrl) + j)) & 1) << (k + 1 + j)
                if any(v is None for v in vals.values()):
                    angs.append(0.0); continue
                p, _ = condicional(ts, Z, z, vals)
                pp = np.zeros(2 ** b); pp[:ts.n] = p
                # prob do bit k = 1 dado os bits altos
                idx = [t for t in range(2 ** b) if (t >> (k + 1)) == (alto >> (k + 1))]
                tot = pp[idx].sum(); um = sum(pp[t] for t in idx if (t >> k) & 1)
                pr1 = um / tot if tot > 0 else 0.0
                angs.append(2 * math.asin(math.sqrt(min(max(pr1, 0), 1))))
            if controles:
                qc.append(UCRYGate(angs), [alvo[k]] + controles)
            else:
                qc.ry(angs[0], alvo[k])
    if medir: qc.measure(range(nq), range(nq))
    return qc


def bits_para_grid(bits, Z, Y, X, b=3):
    s = bits[::-1]
    v = [int(s[b * i:b * i + b][::-1], 2) for i in range(Z * Y * X)]
    return np.array(v).reshape(Z, Y, X)
