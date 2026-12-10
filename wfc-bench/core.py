"""Funções comuns: validação de mapas, distribuição condicional local
(usada pelo QWFC e pelo seu gêmeo clássico) e distribuições exatas."""
import itertools
import numpy as np

NONE = -1  # vizinho inexistente (borda) ou ainda não decidido


def is_valid(grid, ts):
    """grid: array (R, C) de inteiros. Retorna True se todas as adjacências valem."""
    g = np.asarray(grid)
    ok_h = ts.H[g[:, :-1], g[:, 1:]].all() if g.shape[1] > 1 else True
    ok_v = ts.V[g[:-1, :], g[1:, :]].all() if g.shape[0] > 1 else True
    return bool(ok_h and ok_v)


def conditional(ts, left, top):
    """Distribuição da peça de uma casa dadas a peça à esquerda e a de cima
    (ordem linha a linha). Retorna (probs, contradição?).
    Se nenhuma peça é permitida, devolve uniforme e marca contradição:
    o mapa resultante sai inválido e é contado como tal."""
    allowed = np.ones(ts.n, dtype=bool)
    if left != NONE:
        allowed &= ts.H[left].astype(bool)
    if top != NONE:
        allowed &= ts.V[top].astype(bool)
    if not allowed.any():
        return np.full(ts.n, 1.0 / ts.n), True
    p = ts.weights * allowed
    return p / p.sum(), False


def all_maps(R, C, n):
    """Todos os n^(R*C) mapas como array (N, R*C), ordem lexicográfica."""
    idx = np.arange(n ** (R * C), dtype=np.int64)
    out = np.empty((idx.size, R * C), dtype=np.int8)
    for k in range(R * C - 1, -1, -1):
        out[:, k] = idx % n
        idx //= n
    return out


def map_key(grid):
    return tuple(int(x) for x in np.asarray(grid).ravel())


def exact_target(ts, R, C):
    """Distribuição-alvo de referência: P(mapa) ∝ Π pesos, só sobre mapas válidos.
    Retorna dict mapa->prob."""
    maps = all_maps(R, C, ts.n)
    g = maps.reshape(-1, R, C)
    ok = np.ones(len(maps), dtype=bool)
    if C > 1:
        ok &= ts.H[g[:, :, :-1], g[:, :, 1:]].all(axis=(1, 2)).astype(bool)
    if R > 1:
        ok &= ts.V[g[:, :-1, :], g[:, 1:, :]].all(axis=(1, 2)).astype(bool)
    w = np.prod(ts.weights[maps[ok]], axis=1)
    w /= w.sum()
    return {tuple(int(x) for x in m): float(p) for m, p in zip(maps[ok], w)}


def exact_sequential(ts, R, C):
    """Distribuição exata do gerador local em ordem fixa (= o que o circuito QWFC
    prepara). Retorna dict mapa->prob (inclui mapas inválidos de contradição)."""
    dist = {(): 1.0}
    for k in range(R * C):
        i, j = divmod(k, C)
        new = {}
        for pref, p in dist.items():
            left = pref[k - 1] if j > 0 else NONE
            top = pref[k - C] if i > 0 else NONE
            q, _ = conditional(ts, left, top)
            for t in range(ts.n):
                if q[t] > 0:
                    new[pref + (t,)] = new.get(pref + (t,), 0.0) + p * q[t]
        dist = new
    return dist


def tvd(p, q):
    """Distância de variação total entre dois dicts mapa->prob."""
    keys = set(p) | set(q)
    return 0.5 * sum(abs(p.get(k, 0.0) - q.get(k, 0.0)) for k in keys)


def empirical(samples):
    """samples: lista de tuplas-mapa. Retorna dict mapa->freq."""
    d = {}
    for s in samples:
        d[s] = d.get(s, 0) + 1
    n = len(samples)
    return {k: v / n for k, v in d.items()}


def era_features(grid, ts):
    """Duas métricas simples para Expressive Range Analysis:
    - densidade: fração de casas com peça de índice >= n/2 ('terra' no tileset costa);
    - heterogeneidade: fração de pares vizinhos com peças diferentes."""
    g = np.asarray(grid)
    dens = float((g >= ts.n // 2).mean())
    diff = 0
    tot = 0
    if g.shape[1] > 1:
        diff += (g[:, :-1] != g[:, 1:]).sum(); tot += g[:, :-1].size
    if g.shape[0] > 1:
        diff += (g[:-1, :] != g[1:, :]).sum(); tot += g[:-1, :].size
    return dens, float(diff / tot) if tot else 0.0
