"""Gráficos del resultado de salud (leen resultados/salud/, que genera analizar_desfase.py).

    python herramientas/graficar_desfase.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
DATOS, GRAF = RAIZ / "resultados" / "salud", RAIZ / "resultados" / "graficos"
AZUL, NARANJO, GRIS, TEXTO, TEXTO2, GRILLA = "#257de0", "#d9662b", "#9c9c9c", "#191919", "#666666", "#e6e6e6"


def coma(v, dec=2):
    return f"{v:.{dec}f}".replace(".", ",").replace("-", "−")


def limpiar(ax, grilla):
    for lado in ("top", "right", "left"):
        ax.spines[lado].set_visible(False)
    ax.spines["bottom"].set_color(GRILLA)
    ax.grid(axis=grilla, color=GRILLA, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=TEXTO2, length=0, labelsize=9)


def guardar(fig, nombre):
    fig.savefig(GRAF / nombre, facecolor="white")
    plt.close(fig)
    print(GRAF / nombre)


# S1 — las dos series, como veces su propio promedio (un solo eje, sin dos escalas)
s = pd.read_csv(DATOS / "series_semanales.csv", parse_dates=["lunes"])
lugares = ["todo el país", "Metropolitana", "Biobío", "Ñuble"]
fig, ejes = plt.subplots(4, 1, figsize=(10, 8.6), dpi=150, sharex=True, sharey=True)
for ax, lugar in zip(ejes, lugares):
    d = s[s.region == lugar].set_index("lunes")
    ax.plot(d.index, d["at"] / d["at"].mean(), color=AZUL, lw=1.8, label="Atenciones respiratorias")
    ax.plot(d.index, d["ho"] / d["ho"].mean(), color=NARANJO, lw=1.8, label="Hospitalizaciones respiratorias desde urgencia")
    ax.set_title(lugar[0].upper() + lugar[1:], loc="left", fontsize=10.5, color=TEXTO)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}×"))
    limpiar(ax, "y")
ejes[0].set_ylim(0, 1.05 * max(linea.get_ydata().max() for ax in ejes for linea in ax.get_lines()))
fig.suptitle("Atenciones y hospitalizaciones respiratorias por semana, 2018-2025", x=0.01, ha="left", fontsize=13, color=TEXTO)
fig.text(0.01, 0.945, "Cada serie en veces su propio promedio semanal", fontsize=10, color=TEXTO2)
fig.legend(*ejes[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.002, 0.94), ncol=2, frameon=False,
           fontsize=9.5, labelcolor=TEXTO2)
fig.tight_layout(rect=(0, 0, 1, 0.915))
guardar(fig, "S1_1_series.png")

# S2 — correlación del país por desfase, y ventaja de «1 semana después» por región
r = pd.read_csv(DATOS / "desfase_regiones.csv")
r = r[r.periodo == "2018-2025"]
fig, (a, b) = plt.subplots(1, 2, figsize=(11, 6), dpi=150, gridspec_kw={"width_ratios": [1, 1.5]})
pais = r[r.region == "todo el país"].iloc[0]
a.plot(range(5), [pais[f"r_{k}"] for k in range(5)], color=AZUL, lw=2, marker="o", ms=8, markeredgecolor="white")
for k in range(5):
    a.text(k, pais[f"r_{k}"] + 0.03, coma(pais[f"r_{k}"], 3), ha="center", fontsize=9.5, color=TEXTO)
a.set_ylim(0, 1)
a.set_xticks(range(5))
a.yaxis.set_major_formatter(FuncFormatter(lambda v, _: coma(v, 1)))
a.set_xlabel("Semanas entre atenciones y hospitalizaciones", fontsize=9.5, color=TEXTO2)
a.set_title("Todo el país: correlación según el desfase", loc="left", fontsize=10.5, color=TEXTO)
limpiar(a, "y")
g = r[r.region != "todo el país"].sort_values("r1_menos_r0").reset_index(drop=True)
clara = g.dif_inf > 0
b.axvline(0, color=TEXTO2, lw=1)
for i, f in g.iterrows():
    col = AZUL if clara[i] else GRIS
    b.plot([f.dif_inf, f.dif_sup], [i, i], color=col, lw=2, solid_capstyle="round")
    b.plot(f.r1_menos_r0, i, "o", color=col, ms=8, markeredgecolor="white")
    if f.dif_inf < -0.12 or f.dif_sup > 0.12:      # intervalos que se salen del gráfico
        b.text(0.118, i + 0.18, f"IC {coma(f.dif_inf)} a {coma(f.dif_sup)}", ha="right", va="bottom", fontsize=8, color=TEXTO2)
b.set_xlim(-0.12, 0.12)
b.set_yticks(range(len(g)), g.region, fontsize=9.5)
b.xaxis.set_major_formatter(FuncFormatter(lambda v, _: coma(v)))
b.set_xlabel("← gana la misma semana      diferencia de correlación      gana 1 semana después →", fontsize=9.5, color=TEXTO2)
b.set_title("Por región: ¿correlaciona más 1 semana después?", loc="left", fontsize=10.5, color=TEXTO)
limpiar(b, "x")
b.tick_params(axis="y", colors=TEXTO)
from matplotlib.lines import Line2D  # noqa: E402
b.legend(handles=[Line2D([], [], color=AZUL, marker="o", lw=2, label="El IC 95 % no incluye el 0"),
                  Line2D([], [], color=GRIS, marker="o", lw=2, label="No se distingue de 0")],
         loc="lower right", frameon=False, fontsize=9, labelcolor=TEXTO2)
fig.suptitle(f"La ventaja de «1 semana después» es chica: es clara en {int(clara.sum())} de 16 regiones", x=0.01, ha="left",
             fontsize=13, color=TEXTO)
fig.tight_layout(rect=(0, 0, 1, 0.97))
guardar(fig, "S1_2_desfase.png")

# S3 — pronóstico con y sin las atenciones
p = pd.read_csv(DATOS / "pronostico.csv")
p = p[p.serie == "todo el país"]
fig, ax = plt.subplots(figsize=(9, 4.6), dpi=150)
for dx, col, color, nom in ((-0.19, "error_sin_atenciones", GRIS, "Solo con las hospitalizaciones anteriores"),
                            (0.19, "error_con_atenciones", AZUL, "Agregando las atenciones respiratorias")):
    ax.bar(p.semanas_adelante + dx, p[col], width=0.36, color=color, label=nom)
    for x, v in zip(p.semanas_adelante + dx, p[col]):
        ax.text(x, v + 3, f"{v:.0f}", ha="center", fontsize=9.5, color=TEXTO)
ax.set_xticks(p.semanas_adelante, [f"{k} semana{'s' if k > 1 else ''}\n({coma(c, 1)} %)" for k, c in zip(p.semanas_adelante, p.cambio_pct)])
ax.set_ylabel("Error medio (hospitalizaciones por semana)", fontsize=9.5, color=TEXTO2)
ax.set_ylim(0, p.error_sin_atenciones.max() * 1.25)
limpiar(ax, "y")
ax.legend(loc="upper left", frameon=False, fontsize=9.5, labelcolor=TEXTO2)
fig.suptitle("Conocer las atenciones mejora un poco el pronóstico de hospitalizaciones", x=0.01, ha="left", fontsize=13, color=TEXTO)
fig.tight_layout(rect=(0, 0, 1, 0.97))
guardar(fig, "S1_3_pronostico.png")
