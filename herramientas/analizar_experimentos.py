"""Resume E1, E2 y E4: tablas en Markdown y CSV y gráficos PNG para el informe.

    python herramientas/analizar_experimentos.py

Lee resultados/E1_formato.csv, E2_particionado.csv, E2_cluster.jsonl y E4_fallas.jsonl.
Escribe resultados/E1_resumen.md, E2_resumen.md, E4_resumen.md (con sus .csv) y
resultados/graficos/E1_*, E2_*, E4_*.png.

Estadística: mediana, mínimo y máximo de las repeticiones (como en la Guía 2).
Los gráficos usan la paleta categórica de referencia (validada: CVD y visión normal
pasan; dos colores quedan bajo 3:1 de contraste, por eso todas las barras llevan su valor).
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
RES = RAIZ / "resultados"
GRAF = RES / "graficos"
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]   # slots 1-4, en orden fijo
SUPERFICIE, TEXTO, TEXTO2, MUTED, GRILLA = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9"

plt.rcParams.update({
    "figure.facecolor": SUPERFICIE, "axes.facecolor": SUPERFICIE, "savefig.facecolor": SUPERFICIE,
    "axes.edgecolor": GRILLA, "axes.labelcolor": TEXTO2, "xtick.color": MUTED, "ytick.color": MUTED,
    "text.color": TEXTO, "axes.titlesize": 12, "axes.titleweight": "medium", "axes.titlelocation": "left",
    "axes.labelsize": 10, "xtick.labelsize": 9, "ytick.labelsize": 9, "legend.fontsize": 9,
    "legend.frameon": False, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRILLA, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "font.family": "DejaVu Sans",
})


def resumir(df: pd.DataFrame, por: list[str], col: str) -> pd.DataFrame:
    g = df.groupby(por, sort=False)[col]
    return pd.DataFrame({"n": g.size(), "mediana": g.median(), "min": g.min(), "max": g.max()}).reset_index()


def a_md(df: pd.DataFrame, decimales: int = 3) -> str:
    cols = list(df.columns)
    filas = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        filas.append("| " + " | ".join(f"{v:.{decimales}f}" if isinstance(v, float) else str(v) for v in r) + " |")
    return "\n".join(filas)


def barras(ax, x, alturas, color, etiquetas, ancho=0.7, desplazamiento=0.0, errores=None):
    b = ax.bar([i + desplazamiento for i in x], alturas, width=ancho, color=color,
               edgecolor=SUPERFICIE, linewidth=2, zorder=3)
    if errores is not None:
        ax.errorbar([i + desplazamiento for i in x], alturas, yerr=errores, fmt="none",
                    ecolor=TEXTO2, elinewidth=0.8, capsize=2, zorder=4)
    arriba = list(errores[1]) if errores is not None else [0] * len(b)
    for rect, txt, extra in zip(b, etiquetas, arriba):
        ax.annotate(txt, (rect.get_x() + rect.get_width() / 2, rect.get_height() + extra), xytext=(0, 3),
                    textcoords="offset points", ha="center", va="bottom", fontsize=8, color=TEXTO2)
    return b


def nota_condiciones() -> str:
    """Si alguna medición se hizo sin enchufar, lo dice en cada gráfico y resumen."""
    ruta = RES / "condiciones_medicion.jsonl"
    if not ruta.exists():
        return ""
    c = [json.loads(l) for l in ruta.read_text(encoding="utf-8").splitlines() if l.strip()]
    if all(x.get("conectado") for x in c):
        return ""
    cpu = [x["cpu_pct_nominal"] for x in c if "cpu_pct_nominal" in x]
    return ("PROVISIONAL: medido con batería" + (f" (CPU al {cpu[-1]} % del nominal al final)" if cpu else "")
            + ". Comparar solo casos medidos intercalados; repetir enchufado.")


def resumen_cpu() -> str:
    """Rendimiento de la CPU muestreado cada 5 s durante la serie (resultados/cpu_durante_medicion.csv)."""
    ruta = RES / "cpu_durante_medicion.csv"
    if not ruta.exists():
        return ""
    c = pd.read_csv(ruta, encoding="utf-8-sig")
    if c.empty:
        return ""
    v = c["cpu_pct_nominal"]
    enchufado = "siempre enchufado" if c["conectado"].astype(str).str.lower().eq("true").all() else "NO siempre enchufado"
    return (f"Condiciones: {enchufado}; CPU al {v.median():.0f} % del nominal (mediana de {len(v)} muestras cada 5 s, "
            f"mín {v.min():.0f} %, máx {v.max():.0f} %), {c['fecha'].iloc[0]} a {c['fecha'].iloc[-1]}.")


NOTA = nota_condiciones()
CPU = resumen_cpu()


def con_nota(md: list[str]) -> list[str]:
    extra = ([f"> {NOTA}", ""] if NOTA else []) + ([CPU, ""] if CPU else [])
    return md[:1] + [""] + extra + md[1:] if extra else md


def guardar(fig, nombre: str) -> None:
    GRAF.mkdir(parents=True, exist_ok=True)
    if NOTA:
        fig.text(0.01, 0.01, NOTA.split(". ")[0] + ". Repetir enchufado.", fontsize=7.5, color=MUTED,
                 ha="left", va="bottom")
        fig.tight_layout(rect=(0, 0.04, 1, 1))
    else:
        fig.tight_layout()
    fig.savefig(GRAF / nombre, dpi=160)
    plt.close(fig)
    print(f"  graficos/{nombre}")


def rango(r) -> list[list[float]]:
    return [[m - lo for m, lo in zip(r["mediana"], r["min"])], [hi - m for m, hi in zip(r["mediana"], r["max"])]]


def e1() -> None:
    ruta = RES / "E1_formato.csv"
    if not ruta.exists():
        return
    df = pd.read_csv(ruta)
    esc = df[df["lector"] == "escritura"]
    tam = esc.groupby("formato", sort=False)["bytes"].first().reset_index()
    tam["MB"] = tam["bytes"] / 1e6
    tam["veces_menor_que_csv"] = tam["bytes"].iloc[0] / tam["bytes"]
    t_esc = resumir(esc, ["formato"], "segundos")
    lec = resumir(df[df["lector"] != "escritura"], ["entorno", "formato", "lector"], "segundos")
    md = ["# E1 — Formato de las particiones", "", "## Tamaño (17 particiones por región)", "",
          a_md(tam[["formato", "MB", "veces_menor_que_csv"]], 2), "", "## Tiempo de escritura (s)", "",
          a_md(t_esc), "", "## Leer + consulta serie_semanal (s)", "", a_md(lec), ""]
    (RES / "E1_resumen.md").write_text("\n".join(con_nota(md)), encoding="utf-8")
    lec.to_csv(RES / "E1_resumen.csv", index=False)

    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    barras(ax, range(len(tam)), tam["MB"], SERIES[0], [f"{v:.2f} MB" for v in tam["MB"]])
    ax.set_xticks(range(len(tam)), tam["formato"])
    ax.set_ylabel("MB en disco")
    ax.set_title("E1 · Tamaño de las 17 particiones según formato")
    ax.grid(axis="x", visible=False)
    guardar(fig, "E1_1_tamano.png")

    anf = lec[lec["entorno"] == "anfitrion"]
    formatos = list(dict.fromkeys(anf["formato"]))
    lectores = ["stdlib", "pandas", "duckdb"]
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    ancho = 0.26
    for k, lector in enumerate(lectores):
        sub = anf[anf["lector"] == lector].set_index("formato")
        xs = [i for i, f in enumerate(formatos) if f in sub.index]
        if not xs:
            continue
        r = sub.loc[[formatos[i] for i in xs]]
        barras(ax, xs, r["mediana"], SERIES[k], [f"{v:.2f}" for v in r["mediana"]], ancho=ancho,
               desplazamiento=(k - 1) * ancho, errores=rango(r))
    ax.set_xticks(range(len(formatos)), formatos)
    ax.set_ylabel("segundos (mediana; barra = mín–máx)")
    ax.set_title("E1 · Leer y consultar en el anfitrión, por lector")
    ax.legend([plt.Rectangle((0, 0), 1, 1, color=c) for c in SERIES[:3]],
              ["stdlib (como el worker)", "pandas", "duckdb"], loc="upper right")
    ax.grid(axis="x", visible=False)
    guardar(fig, "E1_2_lectura_anfitrion.png")

    vm = lec[lec["entorno"] == "vm_nodo1"]
    if len(vm):
        comp = pd.concat([vm.assign(donde="VM nodo1 (1 vCPU)"),
                          anf[anf["lector"] == "stdlib"].assign(donde="anfitrión")])
        fig, ax = plt.subplots(figsize=(6.0, 3.2))
        for k, donde in enumerate(["anfitrión", "VM nodo1 (1 vCPU)"]):
            r = comp[comp["donde"] == donde].set_index("formato").loc[["csv", "csv.gz"]]
            barras(ax, [0, 1], r["mediana"], SERIES[k], [f"{v:.2f}" for v in r["mediana"]], ancho=0.36,
                   desplazamiento=(k - 0.5) * 0.36, errores=rango(r))
        ax.set_xticks([0, 1], ["csv", "csv.gz"])
        ax.set_ylabel("segundos (mediana)")
        ax.set_title("E1 · Lector stdlib: anfitrión vs VM")
        ax.set_ylim(0, comp["max"].max() * 1.4)
        ax.legend([plt.Rectangle((0, 0), 1, 1, color=c) for c in SERIES[:2]], ["anfitrión", "VM nodo1 (1 vCPU)"],
                  loc="upper left", ncol=2)
        ax.grid(axis="x", visible=False)
        guardar(fig, "E1_3_stdlib_vm.png")


def e2() -> None:
    rp, rc = RES / "E2_particionado.csv", RES / "E2_cluster.jsonl"
    if not (rp.exists() and rc.exists()):
        return
    part = pd.read_csv(rp)
    cl = pd.DataFrame([json.loads(l) for l in rc.read_text(encoding="utf-8").splitlines() if l.strip()])
    p = resumir(part, ["esquema"], "segundos_particionar").merge(
        part.groupby("esquema")[["archivos", "bytes"]].first().reset_index())
    t = resumir(cl, ["esquema", "escenario"], "t_total")
    piv = t.pivot(index="esquema", columns="escenario", values="mediana").reindex(p["esquema"])
    piv["speedup"] = piv["local"] / piv["distribuido"]
    piv["eficiencia"] = piv["speedup"] / 2
    piv["ms_por_tarea_local"] = 1000 * piv["local"] / p.set_index("esquema")["archivos"]
    piv["ms_por_tarea_distribuido"] = 1000 * piv["distribuido"] / p.set_index("esquema")["archivos"]
    piv = piv.reset_index()
    correctas = f"{int(cl['igual_a_pandas'].sum())} de {len(cl)}"
    md = ["# E2 — Granularidad de las particiones", "", f"Corridas idénticas a Pandas: {correctas}.", "",
          "## Particionar en el anfitrión (s)", "", a_md(p), "", "## Consulta en el clúster (t_total, s)", "",
          a_md(t), "", "## Speedup con 2 workers y costo por tarea", "", a_md(piv), ""]
    (RES / "E2_resumen.md").write_text("\n".join(con_nota(md)), encoding="utf-8")
    piv.to_csv(RES / "E2_resumen.csv", index=False)

    esquemas = list(p["esquema"])
    etiquetas = [f"{e}\n({n} archivos)" for e, n in zip(esquemas, p["archivos"])]
    fig, ax = plt.subplots(figsize=(7.0, 3.6))
    for k, esc in enumerate(["local", "distribuido"]):
        r = t[t["escenario"] == esc].set_index("esquema").loc[esquemas]
        barras(ax, range(len(esquemas)), r["mediana"], SERIES[k], [f"{v:.2f}" for v in r["mediana"]],
               ancho=0.36, desplazamiento=(k - 0.5) * 0.36, errores=rango(r))
    ax.set_xticks(range(len(esquemas)), etiquetas)
    ax.set_ylabel("segundos (mediana; barra = mín–máx)")
    ax.set_title("E2 · Consulta en el clúster según la granularidad")
    ax.legend([plt.Rectangle((0, 0), 1, 1, color=c) for c in SERIES[:2]],
              ["local (nodo0, p = 1)", "distribuido (2 workers)"], loc="upper left")
    ax.grid(axis="x", visible=False)
    guardar(fig, "E2_1_tiempos.png")

    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    barras(ax, range(len(esquemas)), piv["speedup"], SERIES[0], [f"{v:.2f}×" for v in piv["speedup"]])
    ax.axhline(2, color=MUTED, linewidth=0.8, linestyle=(0, (4, 3)))
    ax.set_ylim(0, 2.3)
    ax.annotate("ideal con 2 workers (2×)", (-0.45, 2), xytext=(0, 3), textcoords="offset points",
                ha="left", va="bottom", fontsize=8, color=MUTED)
    ax.axhline(1, color=GRILLA, linewidth=0.8)
    ax.set_xticks(range(len(esquemas)), etiquetas)
    ax.set_ylabel("speedup (local / distribuido)")
    ax.set_title("E2 · Speedup con 2 workers")
    ax.grid(axis="x", visible=False)
    guardar(fig, "E2_2_speedup.png")


def e4() -> None:
    ruta = RES / "E4_fallas.jsonl"
    if not ruta.exists():
        return
    d = pd.DataFrame([json.loads(l) for l in ruta.read_text(encoding="utf-8").splitlines() if l.strip()])
    orden = ["sin_falla", "detenido", "congelado", "congelado_t2", "corrupta"]
    r = resumir(d, ["caso"], "t_total").set_index("caso").reindex([o for o in orden if o in set(d["caso"])])
    extra = d.groupby("caso").agg(timeout=("timeout", "first"), reintentos_mediana=("reintentos", "median"),
                                  completas=("estado", lambda s: int((s == "completo").sum())),
                                  identicas=("igual_a_pandas", "sum"))
    r = r.join(extra).reset_index()
    base = r.loc[r["caso"] == "sin_falla", "mediana"].iloc[0]
    r["costo_extra_s"] = r["mediana"] - base
    md = ["# E4 — Tolerancia a fallas con reasignación", "",
          "Esquema region-anio (49 tareas), 2 workers con réplica 2, falla a 1,5 s del inicio.", "",
          a_md(r), ""]
    (RES / "E4_resumen.md").write_text("\n".join(con_nota(md)), encoding="utf-8")
    r.to_csv(RES / "E4_resumen.csv", index=False)

    nombres = {"sin_falla": "sin falla", "detenido": "worker matado", "congelado": "VM congelada\n(timeout 5 s)",
               "congelado_t2": "VM congelada\n(timeout 2 s)", "corrupta": "disco dañado"}
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    barras(ax, range(len(r)), r["mediana"], SERIES[0],
           [f"{m:.2f} s\n{c}/{n} correctas" for m, c, n in zip(r["mediana"], r["identicas"], r["n"])],
           errores=rango(r))
    ax.set_xticks(range(len(r)), [nombres[c] for c in r["caso"]])
    ax.set_ylabel("t_total (s, mediana; barra = mín–máx)")
    ax.set_title("E4 · Tiempo de la consulta según la falla")
    ax.set_ylim(0, r["max"].max() * 1.3)
    ax.grid(axis="x", visible=False)
    guardar(fig, "E4_1_fallas.png")


if __name__ == "__main__":
    print("Resúmenes y gráficos:")
    e1()
    e2()
    e4()
