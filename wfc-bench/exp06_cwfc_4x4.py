"""Exp. 6b: WFC clássico (restart e backtracking) em 4x4, como referência para o HWFC e o QWFC."""
import json, time
import numpy as np
from tiles import TILESETS
from core import map_key, is_valid, era_features, tvd
from exp01 import era_hist
from exp05 import amostrador_seq
import cwfc

rng = np.random.default_rng(6); out = []
for tsn in ("costa", "direcional"):
    ts = TILESETS[tsn]()
    ideal = [m for m in amostrador_seq(ts, 4, 4, np.random.default_rng(5), 2000) if is_valid(np.array(m).reshape(4, 4), ts)]
    ref = era_hist([(era_features(np.array(m).reshape(4, 4), ts), 1.0) for m in ideal])
    for nome, bt in (("CWFC restart", False), ("CWFC backtracking", True)):
        t0 = time.time(); maps = []; st = {"contradictions": 0, "backtracks": 0, "restarts": 0}
        for _ in range(2000):
            g, s = cwfc.wfc(ts, 4, 4, rng, backtrack=bt)
            for k in st: st[k] += s[k]
            if g is not None: maps.append(map_key(g))
        v = [m for m in maps if is_valid(np.array(m).reshape(4, 4), ts)]
        h = era_hist([(era_features(np.array(m).reshape(4, 4), ts), 1.0) for m in v])
        r = {"tileset": tsn, "grid": "4x4", "metodo": nome, "amostras": 2000, "taxa_validos": len(v) / 2000,
             "mapas_unicos_validos": len(set(v)), "tvd_era_ref": tvd(h, ref), "contradicoes_por_mapa": st["contradictions"] / 2000,
             "reinicios_por_mapa": st["restarts"] / 2000, "backtracks_por_mapa": st["backtracks"] / 2000, "ms_por_mapa": 1000 * (time.time() - t0) / 2000}
        out.append(r); print({k: (round(x, 3) if isinstance(x, float) else x) for k, x in r.items()})
json.dump(out, open("results/exp06_cwfc.json", "w"), indent=1, ensure_ascii=False)
