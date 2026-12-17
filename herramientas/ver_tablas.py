"""Muestra en la terminal las tablas del proyecto (para enseñarlas en la presentación).

    python herramientas/ver_tablas.py               # la tabla principal: columnas, filas de ejemplo y totales por año
    python herramientas/ver_tablas.py --lista       # qué tablas hay, dónde están y cuántas filas tienen
    python herramientas/ver_tablas.py --todas       # la lista y luego cada tabla (columnas y filas de ejemplo)
    python herramientas/ver_tablas.py --tabla egresos           # una tabla en particular
    python herramientas/ver_tablas.py --region Ñuble --anio 2024   # filas de una partición de la tabla principal

Lee con DuckDB las copias locales (las mismas que están en MinIO); no necesita internet ni Docker.
"""
import argparse
import json
import sys
from pathlib import Path

import duckdb
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
RAIZ = Path(__file__).resolve().parents[1]
PART = RAIZ / "datos" / "particiones" / "urgencias-region-anio-parquet"
PREP = RAIZ / "datos" / "preparados"

# nombre: (dónde está, para qué sirve)
TABLAS = {
    "urgencias": ("MinIO: 128 Parquet y 128 csv.gz", "atenciones de urgencia 2018-2025 (la principal)"),
    "manifiesto": ("MinIO: manifiesto.json", "control de cada partición: filas, suma y SHA-256"),
    "egresos": ("local: datos/preparados/", "egresos hospitalarios por año (sin fecha)"),
    "causas": ("local: datos/preparados/", "causas que aparecen cada año"),
    "asignacion": ("local: datos/preparados/", "cómo se asignó la región"),
}

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--lista", action="store_true")
ap.add_argument("--todas", action="store_true")
ap.add_argument("--tabla", choices=list(TABLAS))
ap.add_argument("--region")
ap.add_argument("--anio", type=int)
ap.add_argument("--filas", type=int, default=10)
a = ap.parse_args()

c = duckdb.connect()
c.execute(f"CREATE VIEW urgencias AS SELECT * FROM read_parquet('{(PART / '*.parquet').as_posix()}')")
m = json.loads((PART / "manifiesto.json").read_text(encoding="utf-8"))
manifiesto = pd.DataFrame([{"archivo": p["archivo"], "region": p["clave"]["region"], "anio": p["clave"]["anio"],
                            "filas": p["filas"], "suma_cantidad": p["suma_cantidad"], "bytes": p["bytes"],
                            "sha256": p["sha256"][:16] + "…"} for p in m["particiones"]])
c.register("manifiesto", manifiesto)
for nombre, archivo in (("egresos", "egresos_anual_region.csv"), ("causas", "urgencias_causas_por_anio.csv"),
                        ("asignacion", "urgencias_asignacion_region.csv")):
    c.execute(f"CREATE VIEW {nombre} AS SELECT * FROM read_csv_auto('{(PREP / archivo).as_posix()}')")


def titulo(texto: str) -> None:
    print(f"\n=== {texto} ===")


def ejemplo(sql: str, params=()) -> None:
    c.execute(sql, list(params))
    print(c.fetch_df().to_string(index=False, max_colwidth=40))


def lista() -> None:
    titulo("Tablas del proyecto")
    filas = []
    for nombre, (donde, que) in TABLAS.items():
        n = c.execute(f"SELECT count(*) FROM {nombre}").fetchone()[0]
        cols = len(c.execute(f"DESCRIBE {nombre}").fetchall())
        filas.append({"tabla": nombre, "filas": f"{n:,}".replace(",", "."), "columnas": cols, "dónde": donde,
                      "para qué": que})
    print(pd.DataFrame(filas).to_string(index=False))


def mostrar(nombre: str) -> None:
    titulo(f"Tabla «{nombre}»: {TABLAS[nombre][1]}")
    c.sql(f"SELECT column_name AS columna, column_type AS tipo FROM (DESCRIBE {nombre})").show()
    if nombre == "urgencias":
        filtro, params = [], []
        if a.region:
            filtro.append("region = ?"); params.append(a.region)
        if a.anio:
            filtro.append("anio = ?"); params.append(a.anio)
        donde = ("WHERE " + " AND ".join(filtro)) if filtro else ""
        titulo(f"{a.filas} filas de ejemplo" + (f" ({', '.join(map(str, params))})" if params else ""))
        ejemplo(f"""SELECT anio, semana, fecha, region, tipo_establecimiento AS establecimiento, causa, grupo_edad,
                    cantidad FROM urgencias {donde} LIMIT {a.filas}""", params)
        titulo("Totales por año (52,1 M filas en 128 particiones)")
        c.sql("""SELECT anio AS año, count(*) AS filas, sum(cantidad) AS atenciones,
                        sum(cantidad) FILTER (WHERE id_causa = 2) AS respiratorias
                 FROM urgencias GROUP BY anio ORDER BY anio""").show()
        titulo("Total")
        c.sql("""SELECT count(*) AS filas, sum(cantidad) AS atenciones, count(DISTINCT region) AS regiones,
                        count(DISTINCT (region, anio)) AS particiones FROM urgencias""").show()
    else:
        titulo(f"{a.filas} filas de ejemplo")
        ejemplo(f"SELECT * FROM {nombre} LIMIT {a.filas}")


if a.lista or a.todas:
    lista()
if a.todas:
    for nombre in TABLAS:
        mostrar(nombre)
elif a.tabla:
    mostrar(a.tabla)
elif not a.lista:
    mostrar("urgencias")
