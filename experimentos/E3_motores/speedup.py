"""E3: speedup por pareja (1 worker contra 2) y carga de la CPU en cada corrida.

    python experimentos/E3_motores/speedup.py

Lee resultados/E3_cluster_definitivo.jsonl y resultados/E3_cpu.csv. Escribe resultados/E3_speedup.csv y .md.
«Hilos ajenos» son los hilos ocupados por todo lo que no es QEMU (otros programas, Docker y Windows), de 8 lógicos.
"""
import json
import math
import statistics as st
import sys
from pathlib import Path

import pandas as pd

RES = Path(__file__).resolve().parents[2] / "resultados"
FILAS, HILOS, T_4GL = 52_101_108, 8, 2.776   # 2,776: t de Student al 95 % con 4 grados de libertad (5 parejas)

sys.stdout.reconfigure(encoding="utf-8")
corridas = [json.loads(x) for x in (RES / "E3_cluster_definitivo.jsonl").read_text(encoding="utf-8").splitlines()]
cpu = pd.read_csv(RES / "E3_cpu.csv", parse_dates=["fecha"])
filas = []
for orden, x in enumerate(corridas, 1):
    caso = x["etiqueta"].removeprefix("e3_")                       # p1_r3
    g = cpu[cpu["caso"] == f"cluster_{caso}"]
    vm = (g["qemu_cpu_s"].iloc[-1] - g["qemu_cpu_s"].iloc[0]) / (g["fecha"].iloc[-1] - g["fecha"].iloc[0]).total_seconds()
    filas.append({"orden": orden, "repeticion": int(caso[-1]), "workers": x["p"], "segundos": round(x["t_total"], 1),
                  "identico": x["igual_a_pandas"], "cpu_pct_nominal": g["cpu_pct_nominal"].median(),
                  "hilos_vm": round(vm, 2), "hilos_ajenos": round(g["cpu_pct_uso"].iloc[1:].mean() / 100 * HILOS - vm, 2)})
d = pd.DataFrame(filas)
d.to_csv(RES / "E3_speedup.csv", index=False)
assert (d.groupby("workers").size() == 5).all(), "se esperaban 5 repeticiones por caso"
t = d.pivot(index="repeticion", columns="workers", values="segundos")
s = t[1] / t[2]
m1, m2 = t[1].median(), t[2].median()
logs = [math.log(v) for v in s]
centro, margen = st.mean(logs), T_4GL * st.stdev(logs) / math.sqrt(len(logs))
c = lambda v, n=2: f"{v:.{n}f}".replace(".", ",")
md = ["# E3 — Speedup del clúster con 52,1 millones de filas", "",
      f"- **Speedup con 2 workers: {c(m1 / m2)}** (mediana {c(m1, 1)} s con 1 worker y {c(m2, 1)} s con 2). Eficiencia {c(m1 / m2 / 2)}.",
      f"- Por pareja va de {c(s.min())} a {c(s.max())}; {int((s >= 1.5).sum())} de 5 llegan a la meta de 1,5. Media geométrica "
      f"{c(math.exp(centro))}, IC 95 % {c(math.exp(centro - margen))} a {c(math.exp(centro + margen))}.",
      f"- Filas por segundo de cada worker (medianas): {FILAS / m1 / 1000:.0f} mil solo y {FILAS / m2 / 2000:.0f} mil cuando trabajan los dos.", "",
      "| Pareja | 1 worker (s) | 2 workers (s) | Speedup | Hilos ajenos (1 / 2 workers) | CPU % nominal (1 / 2 workers) |", "|---|---|---|---|---|---|"]
for r in t.index:
    a, b = (d[(d["repeticion"] == r) & (d["workers"] == p)].iloc[0] for p in (1, 2))
    md.append(f"| {r} | {c(t[1][r], 1)} | {c(t[2][r], 1)} | {c(s[r])} | {c(a['hilos_ajenos'], 1)} / {c(b['hilos_ajenos'], 1)} | "
              f"{a['cpu_pct_nominal']:.0f} / {b['cpu_pct_nominal']:.0f} |")
md += ["", "El notebook no estuvo libre de otros programas: en la pareja 2 ocuparon casi 4 de los 8 hilos durante la corrida con 2 "
       "workers. No se descartó ninguna corrida, porque elegir cuáles sacar después de ver los tiempos sesgaría el resultado."]
(RES / "E3_speedup.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
print("\n".join(md))
