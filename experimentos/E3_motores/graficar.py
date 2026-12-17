"""Gráfico E3_1: mediana de tiempo por motor para la misma consulta (lee resultados/E3_motores.csv).

    python experimentos/E3_motores/graficar.py

Barras horizontales ordenadas de más rápido a más lento, con el valor escrito al final de cada barra.
Azul = clúster propio (motor MapReduce en las VM); gris = motores de referencia en el anfitrión o en Docker.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
AZUL, GRIS, TEXTO, TEXTO2, GRILLA = "#257de0", "#9c9c9c", "#191919", "#666666", "#e6e6e6"

df = pd.read_csv(RAIZ / "resultados" / "E3_motores.csv")
g = df.groupby("motor", sort=False)["segundos"]
res = g.median().sort_values(ascending=False)
min_, max_ = g.min()[res.index], g.max()[res.index]
propio = [m.startswith("Clúster propio") for m in res.index]

fig, ax = plt.subplots(figsize=(10, 0.62 * len(res) + 1.6), dpi=150)
y = range(len(res))
ax.barh(list(y), res.values, height=0.55, color=[AZUL if p else GRIS for p in propio],)
for i, v in enumerate(res.values):
    if propio[i]:   # rango entre repeticiones; en los demás motores no se alcanza a ver
        ax.plot([min_.iloc[i], max_.iloc[i]], [i, i], color=TEXTO, linewidth=1.2, marker="|", markersize=8)
    ax.text((max_.iloc[i] if propio[i] else v) + res.max() * 0.015, i, f"{v:,.1f} s".replace(",", "X").replace(".", ",").replace("X", "."),
            va="center", ha="left", fontsize=10, color=TEXTO)
ax.set_yticks(list(y), res.index, fontsize=10, color=TEXTO)
ax.set_xlabel("Mediana del tiempo de la consulta, 5 repeticiones (segundos).\nLínea negra: mínimo y máximo", color=TEXTO2, fontsize=10)
ax.set_xlim(0, max_.max() * 1.15)
ax.grid(axis="x", color=GRILLA, linewidth=0.8)
ax.set_axisbelow(True)
for lado in ("top", "right", "left"):
    ax.spines[lado].set_visible(False)
ax.spines["bottom"].set_color(GRILLA)
ax.tick_params(axis="both", colors=TEXTO2, length=0)
fig.suptitle("Misma consulta sobre 52,1 M de filas (serie semanal respiratoria por región)",
             x=0.01, ha="left", fontsize=12, color=TEXTO)
from matplotlib.patches import Patch  # noqa: E402
ax.legend(handles=[Patch(color=AZUL, label="Clúster propio (VM QEMU, 256 MB, 1 vCPU)"),
                   Patch(color=GRIS, label="Referencias en un solo equipo")],
          loc="center right", frameon=False, fontsize=9, labelcolor=TEXTO2)
fig.tight_layout()
salida = RAIZ / "resultados" / "graficos" / "E3_1_motores.png"
salida.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(salida, facecolor="white")
print(salida)
