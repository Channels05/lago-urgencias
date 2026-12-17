"""E3: la misma consulta en cada motor, sobre los 52,1 M de filas del lago.

Consulta: serie semanal de atenciones respiratorias (id_causa = 2) por región, año y semana DEIS.

    python experimentos/E3_motores/comparar_motores.py                 # DuckDB, Pandas y Spark, 3 repeticiones
    python experimentos/E3_motores/comparar_motores.py --sin-spark

El clúster propio (1 y 2 workers en las VM, leyendo csv.gz desde MinIO) se mide aparte con
medir_definitivo.py y queda en resultados/E3_cluster_definitivo.jsonl; este script lo suma al cuadro.
Cada resultado se compara con la referencia (herramientas/referencia.py). Medir siempre enchufado.

Salida: resultados/E3_motores.csv, resultados/E3_motores_resumen.md y resultados/graficos/E3_1_motores.png.
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import duckdb
import pandas as pd
import pyarrow.dataset as ds

RAIZ = Path(__file__).resolve().parents[2]
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ / "herramientas"))
import lago  # noqa: E402
import referencia as REF  # noqa: E402

PARQUET = REF.PARQUET
RES = RAIZ / "resultados"


def ordenar(df: pd.DataFrame) -> pd.DataFrame:
    df = df.astype({"anio": "int64", "semana": "int64", "cantidad": "int64"})
    return df.sort_values(["region", "anio", "semana"]).reset_index(drop=True)[["region", "anio", "semana", "cantidad"]]


def duckdb_local() -> pd.DataFrame:
    return duckdb.connect().execute(
        f"SELECT region, anio, semana, sum(cantidad) cantidad FROM read_parquet('{PARQUET.as_posix()}/*.parquet') "
        "WHERE id_causa = 2 GROUP BY ALL").df()


def duckdb_minio() -> pd.DataFrame:
    env = lago.leer_env()
    c = duckdb.connect()
    c.execute("LOAD httpfs")
    c.execute(f"""CREATE SECRET (TYPE s3, KEY_ID '{env['MINIO_ROOT_USER']}', SECRET '{env['MINIO_ROOT_PASSWORD']}',
        ENDPOINT '127.0.0.1:9100', URL_STYLE 'path', USE_SSL false, REGION 'us-east-1')""")
    return c.execute("SELECT region, anio, semana, sum(cantidad) cantidad FROM "
                     "read_parquet('s3://lago-urgencias/urgencias/parquet/region-anio/*.parquet') "
                     "WHERE id_causa = 2 GROUP BY ALL").df()


def pandas_local() -> pd.DataFrame:
    t = ds.dataset(sorted(str(x) for x in PARQUET.glob("*.parquet")), format="parquet").to_table(
        columns=["region", "anio", "semana", "id_causa", "cantidad"], filter=ds.field("id_causa") == 2)
    df = t.to_pandas()
    return df.groupby(["region", "anio", "semana"], as_index=False)["cantidad"].sum()


def medir(nombre: str, f, reps: int, ref: pd.DataFrame) -> list[dict]:
    filas = []
    for i in range(1, reps + 1):
        t0 = time.perf_counter()
        r = f()
        t = time.perf_counter() - t0
        filas.append({"motor": nombre, "repeticion": i, "segundos": round(t, 3), "identico": ordenar(r).equals(ref)})
        print(f"  {nombre} #{i}: {t:.2f} s, idéntico: {filas[-1]['identico']}", flush=True)
    return filas


def spark(reps: int, ref: pd.DataFrame) -> list[dict]:
    salida = AQUI / "salida"
    salida.mkdir(exist_ok=True)
    (salida / "spark_tiempos.jsonl").unlink(missing_ok=True)
    r = subprocess.run(["docker", "compose", "--profile", "job", "run", "--rm", "spark", "/opt/spark/bin/spark-submit",
                        "--master", "local[*]", "--driver-memory", "3g", "/opt/e3/spark_serie.py",
                        "--repeticiones", str(reps)], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    if r.returncode != 0:
        print(r.stderr[-2000:])
        raise SystemExit("Spark falló")
    identico = ordenar(pd.read_csv(salida / "spark_serie.csv")).equals(ref)
    filas = []
    for l in (salida / "spark_tiempos.jsonl").read_text(encoding="utf-8").splitlines():
        x = json.loads(l)
        filas.append({"motor": "Spark local[*] desde MinIO", "repeticion": x["repeticion"], "segundos": x["segundos"],
                      "identico": identico})
        print(f"  Spark #{x['repeticion']}: {x['segundos']:.2f} s, idéntico: {identico}", flush=True)
    return filas


def cluster() -> list[dict]:
    """Corridas del clúster propio: la serie definitiva si existe; si no, la primera (una corrida por caso)."""
    ruta = RES / "E3_cluster_definitivo.jsonl"
    if not ruta.exists():
        ruta = RES / "E3_minio_cluster.jsonl"
    if not ruta.exists():
        return []
    filas, n = [], {}
    for l in ruta.read_text(encoding="utf-8").splitlines():
        x = json.loads(l)
        if x.get("accion") != "correr" or x.get("estado") != "completo":
            continue
        n[x["p"]] = n.get(x["p"], 0) + 1
        filas.append({"motor": f"Clúster propio, {x['p']} worker(s) en VM (csv.gz desde MinIO)", "repeticion": n[x["p"]],
                      "segundos": round(x["t_total"], 3), "identico": x["igual_a_pandas"]})
    return filas


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repeticiones", type=int, default=3)
    ap.add_argument("--sin-spark", action="store_true")
    ap.add_argument("--solo-resumen", action="store_true", help="rehacer el resumen desde resultados/E3_motores.csv")
    a = ap.parse_args()
    ref = ordenar(REF.serie_semanal({"id_causa": "2"}))
    print(f"Referencia: {len(ref)} filas, suma {ref['cantidad'].sum():,}")
    if a.solo_resumen:
        return resumir(pd.read_csv(RES / "E3_motores.csv"), len(ref))
    filas = []
    filas += medir("DuckDB, Parquet local", duckdb_local, a.repeticiones, ref)
    filas += medir("DuckDB, Parquet desde MinIO", duckdb_minio, a.repeticiones, ref)
    filas += medir("Pandas + pyarrow, Parquet local", pandas_local, a.repeticiones, ref)
    if not a.sin_spark:
        filas += spark(a.repeticiones, ref)
    filas += cluster()
    df = pd.DataFrame(filas)
    df.to_csv(RES / "E3_motores.csv", index=False)
    return resumir(df, len(ref))


def resumir(df: pd.DataFrame, filas_ref: int) -> int:
    res = (df.groupby("motor", sort=False)
           .agg(n=("segundos", "size"), mediana_s=("segundos", "median"), min_s=("segundos", "min"),
                max_s=("segundos", "max"), identico=("identico", "all")).reset_index().sort_values("mediana_s"))
    lineas = [f"# E3 — Misma consulta en cada motor ({datetime.now():%d-%m-%Y %H:%M})", "",
              "Serie semanal de atenciones respiratorias (id_causa = 2) por región, año y semana sobre las 52.101.108 "
              f"filas. Referencia: DuckDB sobre Parquet ({filas_ref} filas de resultado).", "",
              "| Motor | n | Mediana (s) | Mín-máx (s) | Idéntico a la referencia | Filas/s (mediana) |",
              "|---|---|---|---|---|---|"]
    cl = lambda x, d=2: f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")   # 1.234,56
    for _, r in res.iterrows():
        lineas.append(f"| {r.motor} | {r.n} | {cl(r.mediana_s)} | {cl(r.min_s)}-{cl(r.max_s)} | "
                      f"{'sí' if r.identico else 'NO'} | {cl(52_101_108 / r.mediana_s, 0)} |")
    lineas += ["", "Notas: Spark corre en un contenedor (local[*]) y no cuenta el arranque de la JVM. El clúster propio "
               "lee csv.gz con la biblioteca estándar de Python en VM de 256 MB y 1 vCPU, descargando cada partición "
               "desde MinIO; su tiempo va desde el inventario hasta el reduce. La primera serie (7-dic, una corrida por "
               "caso) quedó en resultados/E3_primera_serie/."]
    (RES / "E3_motores_resumen.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n".join(lineas))
    return 0


if __name__ == "__main__":
    sys.exit(main())
