"""Análisis de salud (objetivo 4): ¿las atenciones respiratorias de urgencia (causa 2) anticipan las
hospitalizaciones respiratorias desde urgencia (causa 7), región por región, 2018-2025?

    python herramientas/analizar_desfase.py            # Parquet local; no necesita MinIO ni el clúster
    python herramientas/analizar_desfase.py --b 500    # menos réplicas, para una prueba rápida

Método principal: correlación de Pearson entre atenciones(t) y hospitalizaciones(t+k), k = 0..4 semanas (lunes a
domingo), con IC 95 % por bootstrap de bloques móviles. Se remuestrean bloques de semanas seguidas, con sus pares
(atención, hospitalización a 0..4 semanas) intactos, porque las semanas vecinas se parecen: remuestrear semanas sueltas
daría intervalos demasiado angostos.

Comprobaciones: otros largos de bloque, por período, por grupo de edad, cambios semana a semana (quita la tendencia y
casi toda la estacionalidad), desfase en días (sumas móviles de 7 días, mirando también desfases negativos), correlación
por rangos (Spearman, resiste los días con registros atípicos), una simulación sin desfase (¿basta la mezcla de edades
para producirlo?) y un pronóstico (¿saber las atenciones de hoy mejora el pronóstico de las hospitalizaciones?).

Salida: resultados/salud/desfase_*.csv y resultados/salud/desfase.json
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "ia"))
import consultas_lago as CL  # noqa: E402

PARQUET = str(RAIZ / "datos" / "particiones" / "urgencias-region-anio-parquet" / "*.parquet").replace("\\", "/")
SALIDA = RAIZ / "resultados" / "salud"
K = 4                 # desfase máximo, en semanas (D8)
BLOQUE = 8            # semanas por bloque del bootstrap
SEMILLA = 7
PERIODOS = {"2018-2025": (2018, 2025), "2018-2019": (2018, 2019), "2020-2021": (2020, 2021), "2022-2025": (2022, 2025)}
EDADES = ["menor de 1", "1 a 4", "5 a 14", "15 a 64", "65 y más"]


def correlaciones(x: np.ndarray, Y: np.ndarray) -> np.ndarray:
    """Pearson de x contra cada columna de Y. Admite un eje inicial de réplicas."""
    xc = x - x.mean(axis=-1, keepdims=True)
    Yc = Y - Y.mean(axis=-2, keepdims=True)
    num = (xc[..., None] * Yc).sum(axis=-2)
    return num / np.sqrt((xc ** 2).sum(axis=-1)[..., None] * (Yc ** 2).sum(axis=-2))


def pares(at: np.ndarray, ho: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Mismas semanas t para todos los desfases, así las correlaciones se pueden comparar entre sí."""
    n = len(at) - K
    return at[:n], np.column_stack([ho[k:k + n] for k in range(K + 1)])


def indices_bloques(n: int, largo: int, b: int, rng) -> np.ndarray:
    inicios = rng.integers(0, n - largo + 1, size=(b, int(np.ceil(n / largo))))
    return (inicios[..., None] + np.arange(largo)).reshape(b, -1)[:, :n]


def analizar(at: np.ndarray, ho: np.ndarray, b: int, largo: int = BLOQUE) -> dict:
    x, Y = pares(at, ho)
    r = correlaciones(x, Y)
    idx = indices_bloques(len(x), largo, b, np.random.default_rng(SEMILLA))
    rb = np.concatenate([correlaciones(x[i], Y[i]) for i in np.array_split(idx, max(1, b // 500))])
    rb = rb[~np.isnan(rb).any(axis=1)]
    mejor = int(r.argmax())
    lo, hi = np.percentile(rb, [2.5, 97.5], axis=0)
    dif = np.percentile(rb[:, 1] - rb[:, 0], [2.5, 97.5])
    frec = np.bincount(rb.argmax(axis=1), minlength=K + 1) / len(rb)
    return {"semanas": len(x), "mejor": mejor, "r": r.round(3).tolist(), "ic_inf": lo.round(3).tolist(),
            "ic_sup": hi.round(3).tolist(), "r1_menos_r0": round(float(r[1] - r[0]), 3),
            "dif_inf": round(float(dif[0]), 3), "dif_sup": round(float(dif[1]), 3),
            "frecuencia_mejor": frec.round(3).tolist()}


def fila(base: dict, a: dict) -> dict:
    f = {**base, "semanas": a["semanas"], "desfase_mejor": a["mejor"], "r_mejor": a["r"][a["mejor"]],
         "ic_inf": a["ic_inf"][a["mejor"]], "ic_sup": a["ic_sup"][a["mejor"]]}
    f |= {f"r_{k}": a["r"][k] for k in range(K + 1)}
    f |= {"r1_menos_r0": a["r1_menos_r0"], "dif_inf": a["dif_inf"], "dif_sup": a["dif_sup"]}
    f |= {f"replicas_mejor_{k}": a["frecuencia_mejor"][k] for k in range(K + 1)}
    return f


def pronostico(at: pd.Series, ho: pd.Series, h: int) -> dict:
    """Error al pronosticar hospitalizaciones a h semanas, dejando fuera un año por vez: con las hospitalizaciones de
    las 2 últimas semanas, y agregando las atenciones de esas mismas 2 semanas. Regresión lineal sobre logaritmos."""
    t = pd.DataFrame({"y": np.log(ho.shift(-h) + 1), "h0": np.log(ho + 1), "h1": np.log(ho.shift(1) + 1),
                      "a0": np.log(at + 1), "a1": np.log(at.shift(1) + 1)}).dropna()
    anio = (t.index + pd.Timedelta(days=3)).year
    err = {"sin": [], "con": []}
    for a in sorted(set(anio)):
        ent, pru = t[anio != a], t[anio == a]
        for caso, cols in (("sin", ["h0", "h1"]), ("con", ["h0", "h1", "a0", "a1"])):
            coef = np.linalg.lstsq(np.c_[np.ones(len(ent)), ent[cols]], ent["y"], rcond=None)[0]
            err[caso].append(np.abs(np.exp(np.c_[np.ones(len(pru)), pru[cols]] @ coef) - np.exp(pru["y"])).to_numpy())
    sin, con = (np.concatenate(err[c]).mean() for c in ("sin", "con"))
    mejora = sum(c.mean() < s.mean() for s, c in zip(err["sin"], err["con"]))
    return {"semanas_adelante": h, "error_sin_atenciones": round(sin, 1), "error_con_atenciones": round(con, 1),
            "cambio_pct": round(100 * (con - sin) / sin, 1), "anios_que_mejoran": mejora, "anios": len(err["sin"])}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--b", type=int, default=2000, help="réplicas bootstrap")
    a = ap.parse_args()
    SALIDA.mkdir(parents=True, exist_ok=True)
    db = duckdb.connect()
    dia = db.execute(f"""SELECT codigo_region AS cod, fecha, grupo_edad AS edad, id_causa AS causa, sum(cantidad)::DOUBLE AS n
        FROM read_parquet('{PARQUET}') WHERE id_causa IN (2, 7) GROUP BY ALL""").df()
    dia["fecha"] = pd.to_datetime(dia["fecha"])
    dias = pd.date_range(dia["fecha"].min(), dia["fecha"].max())

    def diaria(d: pd.DataFrame) -> pd.DataFrame:
        t = d.pivot_table(index="fecha", columns="causa", values="n", aggfunc="sum").reindex(dias).fillna(0.0)
        return t.rename(columns={2: "at", 7: "ho"})

    def semanal(t: pd.DataFrame) -> pd.DataFrame:
        s = t.groupby(t.index - pd.to_timedelta(t.index.weekday, unit="D")).sum()
        return s.iloc[1:-1]   # como en el asistente: sin la primera ni la última semana (pueden venir cortadas)

    lugares = {"todo el país": diaria(dia)}
    for cod, nombre in CL.REGIONES.items():
        lugares[nombre] = diaria(dia[dia["cod"] == cod])
    sem = {k: semanal(v) for k, v in lugares.items()}
    pd.concat({k: v for k, v in sem.items()}, names=["region", "lunes"]).reset_index().to_csv(
        SALIDA / "series_semanales.csv", index=False, encoding="utf-8", lineterminator="\n")

    # 1) principal y 2) por período
    filas = []
    for nombre, s in sem.items():
        for per, (d, h) in PERIODOS.items():
            anio = (s.index + pd.Timedelta(days=3)).year   # año del jueves de la semana
            p = s[(anio >= d) & (anio <= h)]
            filas.append(fila({"region": nombre, "periodo": per}, analizar(p["at"].values, p["ho"].values, a.b)))
    res = pd.DataFrame(filas)
    res.to_csv(SALIDA / "desfase_regiones.csv", index=False, encoding="utf-8", lineterminator="\n")
    print(res[res.periodo == "2018-2025"][["region", "semanas", "desfase_mejor", "r_mejor", "ic_inf", "ic_sup", "r_0", "r_1",
          "r_2", "r1_menos_r0", "dif_inf", "dif_sup", "replicas_mejor_0", "replicas_mejor_1", "replicas_mejor_2"]].to_string(index=False))
    print("\nDesfase con mayor correlación, por período (regiones por desfase):")
    solo = res[res.region != "todo el país"]
    print(solo.groupby(["periodo", "desfase_mejor"]).size().unstack(fill_value=0))
    print(res[res.region == "todo el país"][["periodo", "desfase_mejor", "r_mejor", "ic_inf", "ic_sup", "r_0", "r_1", "r_2"]].to_string(index=False))

    # 3) otros largos de bloque
    filas = []
    for largo in (4, 8, 13, 26):
        for nombre, s in sem.items():
            filas.append(fila({"bloque": largo, "region": nombre}, analizar(s["at"].values, s["ho"].values, a.b, largo)))
    blo = pd.DataFrame(filas)
    blo.to_csv(SALIDA / "desfase_bloques.csv", index=False, encoding="utf-8", lineterminator="\n")
    print("\nSensibilidad al largo del bloque (país y regiones donde r1-r0 tiene IC sobre 0):")
    print(blo.groupby("bloque").apply(lambda g: pd.Series({
        "pais_ic": f"{g.iloc[0].ic_inf}-{g.iloc[0].ic_sup}", "regiones_r1>r0": int((g.iloc[1:].dif_inf > 0).sum()),
        "regiones_r1<r0": int((g.iloc[1:].dif_sup < 0).sum())}), include_groups=False))

    # 4) por edad, en todo el país: ¿el desfase existe dentro de cada grupo o sale de mezclarlos?
    filas = []
    for e in EDADES:
        s = semanal(diaria(dia[dia["edad"] == e]))
        for per in ("2018-2025", "2022-2025"):
            d, h = PERIODOS[per]
            anio = (s.index + pd.Timedelta(days=3)).year
            p = s[(anio >= d) & (anio <= h)]
            f = fila({"edad": e, "periodo": per}, analizar(p["at"].values, p["ho"].values, a.b))
            filas.append(f | {"atenciones": int(p["at"].sum()), "hospitalizaciones": int(p["ho"].sum())})
    eda = pd.DataFrame(filas)
    eda.to_csv(SALIDA / "desfase_edades.csv", index=False, encoding="utf-8", lineterminator="\n")
    print("\nPor edad, todo el país:")
    print(eda[["edad", "periodo", "atenciones", "hospitalizaciones", "desfase_mejor", "r_mejor", "ic_inf", "ic_sup", "r_0", "r_1",
               "r_2", "r1_menos_r0", "dif_inf", "dif_sup"]].to_string(index=False))

    # 5) cambios semana a semana (diferencia de logaritmos)
    filas = []
    for nombre, s in sem.items():
        dl = np.log(s + 1).diff().dropna()
        filas.append(fila({"region": nombre}, analizar(dl["at"].values, dl["ho"].values, a.b)))
    cam = pd.DataFrame(filas)
    cam.to_csv(SALIDA / "desfase_cambios.csv", index=False, encoding="utf-8", lineterminator="\n")
    print("\nCon cambios semana a semana:")
    print(cam[["region", "desfase_mejor", "r_mejor", "ic_inf", "ic_sup", "r_0", "r_1", "r_2", "r_3", "r_4"]].to_string(index=False))

    # 6) en días, con sumas móviles de 7 días; k < 0 = las hospitalizaciones se mueven antes
    filas = []
    for nombre, t in lugares.items():
        for per in ("2018-2025", "2022-2025"):
            d, h = PERIODOS[per]
            m = t.rolling(7).sum().dropna()
            m = m[(m.index.year >= d) & (m.index.year <= h)]
            x, y = m["at"].values, m["ho"].values
            r = {k: np.corrcoef(x[14:len(x) - 28], y[14 + k:len(y) - 28 + k])[0, 1] for k in range(-14, 29)}
            mejor = max(r, key=r.get)
            filas.append({"region": nombre, "periodo": per, "dias_mejor": mejor, "r_mejor": round(r[mejor], 3),
                          "r_dia0": round(r[0], 3), **{f"r_{k}": round(v, 4) for k, v in r.items()}})
    dd = pd.DataFrame(filas)
    dd.to_csv(SALIDA / "desfase_dias.csv", index=False, encoding="utf-8", lineterminator="\n")
    print("\nEn días:")
    print(dd.pivot(index="region", columns="periodo", values="dias_mejor").to_string())

    # 7) correlación por rangos
    filas = [fila({"region": k}, analizar(s["at"].rank().values, s["ho"].rank().values, a.b)) for k, s in sem.items()]
    ran = pd.DataFrame(filas)
    ran.to_csv(SALIDA / "desfase_rangos.csv", index=False, encoding="utf-8", lineterminator="\n")
    print("\nPor rangos (Spearman):")
    print(ran[["region", "desfase_mejor", "r_mejor", "ic_inf", "ic_sup", "r_0", "r_1", "r_2", "r1_menos_r0", "dif_inf",
               "dif_sup"]].to_string(index=False))

    # 8) simulación: hospitalizaciones en la misma semana de la consulta, con la tasa fija de cada edad
    edad = {e: semanal(diaria(dia[dia["edad"] == e])) for e in EDADES}
    simulada = sum(t["at"] * (t["ho"].sum() / t["at"].sum()) for t in edad.values())
    r_sim = analizar(sem["todo el país"]["at"].values, simulada.values, a.b)["r"]
    print("\nSimulación sin desfase, solo mezcla de edades: r por semana de desfase =", r_sim)

    # 9) pronóstico
    filas = [pronostico(s["at"], s["ho"], h) | {"serie": n} for n, s in (("todo el país", sem["todo el país"]),
             ("65 y más", edad["65 y más"])) for h in range(1, K + 1)]
    filas += [pronostico(s["at"], s["ho"], 1) | {"serie": n} for n, s in sem.items() if n != "todo el país"]
    pro = pd.DataFrame(filas)
    pro.to_csv(SALIDA / "pronostico.csv", index=False, encoding="utf-8", lineterminator="\n")
    print("\nPronóstico de hospitalizaciones, error absoluto medio por semana:")
    print(pro[["serie"] + [c for c in pro if c != "serie"]].to_string(index=False))

    # 10) semana más alta entre abril y septiembre
    s = sem["todo el país"]
    inv = s[(s.index.month >= 4) & (s.index.month <= 9)]
    pk = pd.DataFrame([{"anio": y, "peak_atenciones": g["at"].idxmax().date(), "peak_hospitalizaciones": g["ho"].idxmax().date(),
                        "semanas": (g["ho"].idxmax() - g["at"].idxmax()).days // 7} for y, g in inv.groupby(inv.index.year)])
    pk.to_csv(SALIDA / "peaks_invierno.csv", index=False, encoding="utf-8", lineterminator="\n")
    print("\nPeaks de invierno:\n" + pk.to_string(index=False))

    p = sem["todo el país"]
    (SALIDA / "desfase.json").write_text(json.dumps({
        "generado": datetime.now().isoformat(timespec="seconds"), "replicas": a.b, "bloque_semanas": BLOQUE, "semilla": SEMILLA,
        "semanas": len(p), "desde": str(p.index.min().date()), "hasta": str(p.index.max().date()),
        "atenciones": int(p["at"].sum()), "hospitalizaciones": int(p["ho"].sum()), "r_simulacion_sin_desfase": r_sim,
        "versiones": {"numpy": np.__version__, "pandas": pd.__version__, "duckdb": duckdb.__version__}},
        ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
