"""Exp. 21: tempo até a solução (TTS) = medições por mapa válido x tempo de QPU por medição,
a partir do job do dia 1 (Exp. 20), contra o tempo do CWFC (CPU) medido aqui.
python exp21_tempo_ate_solucao.py -> results/exp21_tts.json"""
import json, time, collections, numpy as np
from tiles import TILESETS
from core import is_valid
import cwfc

J = json.load(open("results/exp20_dia1_job.json")); D = json.load(open("results/exp20_dia1_chip.json"))
QPU_S = 13.0; SHOTS = 1000 * len(D); t_shot = QPU_S / SHOTS  # tempo cobrado de QPU por medição
agg = collections.defaultdict(list)
for c in D: agg[(c["tileset"], c["grid"], c["versao"])].append(c["taxa_validos"])
rng = np.random.default_rng(2112); out = []
cw = {}
for t in ("costa", "direcional"):
    for g in ("2x2", "2x3", "3x3"):
        R, C = map(int, g.split("x")); ts = TILESETS[t](); n = 0; t0 = time.perf_counter()
        while n < 300:
            m, _ = cwfc.wfc(ts, R, C, rng, backtrack=False); n += m is not None and is_valid(m, ts)
        cw[(t, g)] = (time.perf_counter() - t0) / n
for k, v in sorted(agg.items()):
    p = float(np.mean(v)); t, g, ver = k; tq = t_shot / p
    out.append({"tileset": t, "grid": g, "versao": ver, "taxa_validos": p, "medicoes_por_mapa_valido": 1 / p,
                "QPU_ms_por_mapa_valido": 1e3 * tq, "CWFC_ms_por_mapa_valido": 1e3 * cw[(t, g)], "razao_QPU_sobre_CWFC": tq / cw[(t, g)]})
json.dump({"QPU_s_cobrados": QPU_S, "medicoes": SHOTS, "ms_por_medicao": 1e3 * t_shot, "nota": "tempo cobrado de QPU; não inclui fila, transpilação nem ida e volta (a latência do job foi 18 s para 36000 medições)", "casos": out}, open("results/exp21_tts.json", "w"), indent=1, ensure_ascii=False)
for o in out: print(o["tileset"], o["grid"], o["versao"], f'{o["taxa_validos"]*100:.1f}%  {o["medicoes_por_mapa_valido"]:.1f} med/mapa  QPU {o["QPU_ms_por_mapa_valido"]:.2f} ms  CWFC {o["CWFC_ms_por_mapa_valido"]:.3f} ms  x{o["razao_QPU_sobre_CWFC"]:.0f}')
