"""Exp. 22: variedade dos mapas (ERA e divergência KL de padrões 2x2) e jogabilidade, cobranças da revisão do artigo.

Geradores, sem ruído:
  cwfc      : WFC clássico com propagação e reinício
  fixa      : ordem fixa (a distribuição do QWFC ideal), todos os mapas
  fixa_val  : ordem fixa, só os mapas válidos (o que sobra se os inválidos forem descartados)
Variedade (Smith e Whitehead; Lucas e Volz):
  densidade e heterogeneidade por mapa (core.era_features), espalhamento no plano dessas duas medidas
  (entropia do histograma 10x10), fração de mapas distintos e KL dos padrões 2x2 em relação ao CWFC.
Jogabilidade, só no dungeon8 (mesma definição do artigo): chão = Chão, Baú ou Ponte, vizinhança de 4;
  'conexo' = todo o chão num único componente; 'baús alcançáveis' = todos os baús no maior componente.
    python exp22_variedade_jogabilidade.py
"""
import json, math
from collections import Counter
import numpy as np
from tiles import TILESETS
from core import is_valid, era_features
from cwfc import wfc, sequential

SEED = 2026


def padroes_2x2(g):
    R, C = g.shape
    return [tuple(g[i:i + 2, j:j + 2].ravel()) for i in range(R - 1) for j in range(C - 1)]


def kl(p, q, eps=1e-6):
    keys = set(p) | set(q); sp = sum(p.values()); sq = sum(q.values())
    return sum((p.get(k, 0) / sp + eps) * math.log((p.get(k, 0) / sp + eps) / (q.get(k, 0) / sq + eps)) for k in keys)


def espalhamento(feats, bins=10):
    h, _, _ = np.histogram2d([f[0] for f in feats], [f[1] for f in feats], bins=bins, range=[[0, 1], [0, 1]])
    p = h.ravel() / h.sum(); p = p[p > 0]
    return float(-(p * np.log2(p)).sum()), int((h > 0).sum())


def jogabilidade(g, ts):
    nm = list(ts.names); walk = {nm.index("Chão"), nm.index("Baú"), nm.index("Ponte")}; bau = nm.index("Baú")
    R, C = g.shape; comp = -np.ones((R, C), int); tam = []
    for i in range(R):
        for j in range(C):
            if g[i, j] in walk and comp[i, j] < 0:
                k = len(tam); comp[i, j] = k; st = [(i, j)]; n = 0
                while st:
                    x, y = st.pop(); n += 1
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        a, b = x + dx, y + dy
                        if 0 <= a < R and 0 <= b < C and g[a, b] in walk and comp[a, b] < 0: comp[a, b] = k; st.append((a, b))
                tam.append(n)
    if not tam: return {"conexo": False, "baus_alcancaveis": False, "tem_bau": False, "fracao_chao_maior": 0.0}
    maior = int(np.argmax(tam)); baus = [(i, j) for i in range(R) for j in range(C) if g[i, j] == bau]
    return {"conexo": len(tam) == 1, "tem_bau": bool(baus), "baus_alcancaveis": bool(baus) and all(comp[b] == maior for b in baus),
            "fracao_chao_maior": tam[maior] / sum(tam)}


if __name__ == "__main__":
    rng = np.random.default_rng(SEED); out = []
    for nome_ts, L, n in (("costa", 6, 1000), ("costa", 10, 300), ("dungeon8", 6, 1000), ("dungeon8", 10, 300)):
        ts = TILESETS[nome_ts]()
        amostras = {"cwfc": [wfc(ts, L, L, rng)[0] for _ in range(n)]}
        fixa = [sequential(ts, L, L, rng)[0] for _ in range(n * 4)]
        amostras["fixa"] = fixa[:n]; amostras["fixa_val"] = [g for g in fixa if is_valid(g, ts)][:n]
        ref = Counter(p for g in amostras["cwfc"] for p in padroes_2x2(g))
        for ger, gs in amostras.items():
            if not gs: continue
            feats = [era_features(g, ts) for g in gs]; ent, celulas = espalhamento(feats)
            pat = Counter(p for g in gs for p in padroes_2x2(g))
            r = {"tileset": nome_ts, "lado": L, "gerador": ger, "mapas": len(gs),
                 "validos": float(np.mean([is_valid(g, ts) for g in gs])),
                 "distintos": len({g.tobytes() for g in gs}) / len(gs),
                 "densidade_media": float(np.mean([f[0] for f in feats])), "heterogeneidade_media": float(np.mean([f[1] for f in feats])),
                 "espalhamento_bits": ent, "celulas_ocupadas": celulas, "padroes_2x2_distintos": len(pat),
                 "kl_padroes_vs_cwfc": kl(pat, ref)}
            if nome_ts == "dungeon8":
                jg = [jogabilidade(g, ts) for g in gs]
                r.update({k: float(np.mean([x[k] for x in jg])) for k in ("conexo", "tem_bau", "baus_alcancaveis", "fracao_chao_maior")})
            out.append(r)
            extra = f" | conexo {r['conexo']:.2f}, baús alcançáveis {r['baus_alcancaveis']:.2f}" if nome_ts == "dungeon8" else ""
            print(f"{nome_ts:9s} {L:2d}x{L:<2d} {ger:8s} n={len(gs):4d} válidos {r['validos']:.2f} distintos {r['distintos']:.2f} "
                  f"espalhamento {ent:.2f} bits ({celulas} células) padrões {len(pat)} KL {r['kl_padroes_vs_cwfc']:.3f}{extra}", flush=True)
    json.dump(out, open("results/exp22_variedade_jogabilidade.json", "w"), indent=1)
