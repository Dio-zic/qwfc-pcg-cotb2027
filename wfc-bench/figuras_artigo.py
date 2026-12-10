# Gera as Figuras 3, 4 e 5 do artigo em PDF vetorial, no tamanho em que aparecem na página,
# a partir dos resultados em results/. Uso: python figuras_artigo.py  (grava em ../artigo/)
import json, math, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

R = os.path.join(os.path.dirname(__file__), "results")
OUT = os.path.join(os.path.dirname(__file__), "..", "artigo")
IN = 1 / 2.54
S = 1.4  # desenha 40% maior e o LaTeX reduz: textos de 7 pt aparecem com cerca de 5 pt, em vetor
TEXTW = 17.78 * IN  # largura do texto no sigconf, 7 pol.
COLW = 8.45 * IN    # largura de uma coluna, 3,33 pol.
plt.rcParams.update({"font.size": 7.5, "axes.labelsize": 7.5, "xtick.labelsize": 7, "ytick.labelsize": 7,
                     "legend.fontsize": 6.5, "axes.linewidth": 0.5, "lines.linewidth": 0.9, "lines.markersize": 2.6,
                     "xtick.major.width": 0.5, "ytick.major.width": 0.5, "xtick.major.size": 2, "ytick.major.size": 2,
                     "pdf.fonttype": 42, "font.family": "DejaVu Sans", "savefig.bbox": "tight", "savefig.pad_inches": 0.02})
COR = {"kingston": "#2B6CB0", "marrakesh": "#D9622B", "fez": "#3E9B6A", "torino": "#C9A227",
       "sherbrooke": "#8E6BBF", "ideal": "#000000", "cwfc": "#9A9A9A", "costa": "#2B6CB0",
       "direcional": "#D9622B", "dungeon8": "#3E9B6A"}


def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def limpa(ax):
    ax.spines[["top", "right"]].set_visible(False)


# ---------------------------------------------------------------- Figura 3: válidos por tamanho
def fig3():
    import csv
    sim = {(r["tileset"], r["grid"], r["metodo"]): (float(r["taxa_validos"]), float(r["taxa_validos_ic95"]))
           for r in csv.DictReader(open(os.path.join(R, "exp03.csv")))}
    grandes = json.load(open(os.path.join(R, "exp06_hwfc.json")))["grandes"]
    g = {(x["tileset"], x["grid"], x["metodo"]): (x["taxa_validos"], x["amostras"]) for x in grandes}
    # chips em 2x2 e 2x3: média de 8 jobs ± IC95 t de Student (Tabela 2)
    tab = {("costa", "2x2"): {"kingston": (.763, .012), "marrakesh": (.685, .014), "fez": (.694, .009)},
           ("direcional", "2x2"): {"kingston": (.652, .017), "marrakesh": (.516, .015), "fez": (.565, .013)},
           ("costa", "2x3"): {"kingston": (.550, .008), "marrakesh": (.537, .016), "fez": (.441, .013)},
           ("direcional", "2x3"): {"kingston": (.434, .013), "marrakesh": (.240, .011), "fez": (.252, .019)}}
    grids = ["2x2", "2x3", "3x3", "4x4"]; X = range(4)
    fig, axs = plt.subplots(1, 2, figsize=(S * 0.40 * TEXTW, S * 0.40 * TEXTW * 814 / 1628), sharey=True)
    for ax, ts in zip(axs, ["costa", "direcional"]):
        ax.axhline(1.0, color=COR["cwfc"], lw=0.8, label="CWFC")
        ideal = [sim[(ts, gr, "QWFC ideal")][0] if gr != "4x4" else g[(ts, "4x4", "QWFC ideal (amostrado)")][0] for gr in grids]
        ax.plot(X, ideal, "o-", color=COR["ideal"], label="QWFC ideal")
        for nome, chave, mk in [("Torino sim.", "QWFC Torino", "s"), ("Sherbrooke sim.", "QWFC Sherbrooke", "^")]:
            ys = [sim[(ts, gr, chave)] for gr in grids[:3]]
            ax.errorbar(range(3), [y for y, _ in ys], yerr=[e for _, e in ys], fmt=mk + "--", color=COR[nome.split()[0].lower()],
                        capsize=1.2, elinewidth=0.5, label=nome)
        for chip in ["kingston", "marrakesh", "fez"]:
            ys = [tab[(ts, gr)][chip] for gr in grids[:2]]
            xs, yv, lo, hi = [0, 1], [y for y, _ in ys], [e for _, e in ys], [e for _, e in ys]
            if chip == "kingston":
                for i, gr in [(2, "3x3"), (3, "4x4")]:
                    p, n = g[(ts, gr, "QWFC chip real")]; a, b = wilson(round(p * n), n)
                    xs.append(i); yv.append(p); lo.append(p - a); hi.append(b - p)
            ax.errorbar(xs, yv, yerr=[lo, hi], fmt="o-", color=COR[chip], capsize=1.2, elinewidth=0.5, label=chip.capitalize())
        ax.set_xticks(list(X)); ax.set_xticklabels([gr.replace("x", "×") for gr in grids]); ax.set_title(ts, fontsize=6, pad=2)
        ax.set_ylim(-0.02, 1.05); limpa(ax)
    axs[0].set_ylabel("taxa de mapas válidos")
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=4, frameon=False, columnspacing=0.8, handlelength=1.6, bbox_to_anchor=(0.5, 0.0))
    fig.tight_layout(pad=0.3, w_pad=0.6, rect=(0, 0.2, 1, 1))
    fig.savefig(os.path.join(OUT, "figura_validos_por_grid.pdf"))


# ---------------------------------------------------------------- Figura 4: modelo de ruído
def fig4():
    import numpy as np
    d = json.load(open(os.path.join(R, "exp12_modelo_ruido.json")))
    m2 = d["modelo2"]; MK = {"ibm_kingston": "o", "ibm_marrakesh": "s", "ibm_fez": "^"}
    fig, ax = plt.subplots(figsize=(S * 0.58 * COLW, S * 0.58 * COLW * 704 / 1364))
    for fam in ["costa", "direcional"]:
        rs = [r for r in d["pontos"] if (r["tileset"].startswith("costa") == (fam == "costa")) and r["v_obs"] > 0]
        for chip, mk in MK.items():
            rc = [r for r in rs if r["chip"] == chip]
            ax.scatter([r["G"] for r in rc], [r["v_obs"] / r["v_ideal"] for r in rc], s=5, marker=mk, alpha=.75,
                       color=COR[fam], linewidths=0)
            if fam == "costa":
                ax.scatter([], [], s=5, marker=mk, color="#555555", label=chip.replace("ibm_", "").capitalize())
        xs = np.linspace(100, 2600, 200)
        ax.plot(xs, np.exp(-m2[fam]["eps"] * xs), color=COR[fam], lw=0.8,
                label=f"{fam}: $e^{{-{m2[fam]['eps'] * 1000:.1f}\\cdot 10^{{-3}} G}}$")
    ax.set_yscale("log"); ax.set_xlabel("portas de 2 qubits, G"); ax.set_ylabel("válidos real / ideal"); ax.set_ylim(1e-4, 1.5)
    ax.legend(fontsize=5.5, frameon=False, ncol=1, handletextpad=0.2, borderaxespad=0.1, loc="lower left", markerscale=1.5)
    limpa(ax); fig.tight_layout(pad=0.2)
    fig.savefig(os.path.join(OUT, "figura_modelo_ruido.pdf"))


# ---------------------------------------------------------------- Figura 5: mapas maiores
def fig5():
    d = json.load(open(os.path.join(R, "exp13_grids_maiores.json")))
    fig, axs = plt.subplots(1, 2, figsize=(S * 0.6 * COLW, S * 0.6 * COLW * 704 / 1584))
    for ts in ["costa", "direcional", "dungeon8"]:
        rs = sorted([r for r in d if r["tileset"] == ts], key=lambda r: int(r["grid"].split("x")[0]))
        L = [int(r["grid"].split("x")[0]) for r in rs]
        axs[0].plot(L, [r["valid_seq"] for r in rs], "o-", color=COR[ts], label=ts)
        axs[0].plot(L, [r["valid_chip_previsto"] for r in rs], "s:", color=COR[ts], alpha=.75)
        axs[1].plot(L, [r["ms_cwfc"] for r in rs], "o-", color=COR[ts])
    axs[0].plot([], [], "s:", color="gray", label="chip previsto")
    axs[0].set_ylabel("válidos, QWFC ideal"); axs[1].set_ylabel("ms por mapa, CWFC"); axs[1].set_yscale("log")
    for ax in axs:
        ax.set_xlabel("lado do mapa"); ax.set_xticks([2, 4, 6, 8, 10]); limpa(ax)
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=4, frameon=False, columnspacing=0.8, handlelength=1.6, bbox_to_anchor=(0.5, 0.0))
    fig.tight_layout(pad=0.2, w_pad=0.6, rect=(0, 0.14, 1, 1))
    fig.savefig(os.path.join(OUT, "figura_grids_maiores.pdf"))


if __name__ == "__main__":
    fig3(); fig4(); fig5(); print("ok")
