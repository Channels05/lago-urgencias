"""Convierte las particiones .csv.gz (PFURG1) a Parquet, una por una, con su propio manifiesto.

    python herramientas/a_parquet.py                       # urgencias-region-anio -> urgencias-region-anio-parquet
    python herramientas/a_parquet.py --verificar           # solo vuelve a leer los Parquet y los compara

Por cada partición comprueba que el Parquet tiene las mismas filas y la misma suma de `cantidad` que el
.csv.gz de origen (según su manifiesto). El manifiesto de salida guarda, por archivo, bytes, SHA-256, filas,
suma y el SHA-256 del .csv.gz del que salió, para poder rastrear cada Parquet hasta el ZIP original del DEIS.

Los workers de las VM siguen leyendo .csv.gz (solo biblioteca estándar, 256 MB de RAM); el Parquet es para
Spark, DuckDB y Pandas (decisión D3 y experimento E1).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import pyarrow as pa
import pyarrow.csv as pcsv
import pyarrow.compute as pc
import pyarrow.parquet as pq

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "motor"))
import particiones as P  # noqa: E402

ORIGEN = RAIZ / "datos" / "particiones" / "urgencias-region-anio"
DESTINO = RAIZ / "datos" / "particiones" / "urgencias-region-anio-parquet"
FIRMA = "PFURG1-PARQUET"
ESQUEMA = pa.schema([
    ("anio", pa.int16()), ("semana", pa.int8()), ("fecha", pa.date32()),
    ("region", pa.string()), ("codigo_region", pa.int8()), ("id_establecimiento", pa.string()),
    ("tipo_establecimiento", pa.string()), ("id_causa", pa.int16()), ("causa", pa.string()),
    ("grupo_edad", pa.string()), ("cantidad", pa.int32()),
])


def leer_parquet(ruta: Path) -> tuple[int, int]:
    t = pq.read_table(ruta, columns=["cantidad"])
    return t.num_rows, int(pc.sum(t["cantidad"]).as_py() or 0)


def convertir() -> int:
    origen = P.cargar_manifiesto(ORIGEN)
    DESTINO.mkdir(parents=True, exist_ok=True)
    salida, inicio = [], time.perf_counter()
    opciones = pcsv.ConvertOptions(column_types=ESQUEMA)
    for i, e in enumerate(origen["particiones"], 1):
        tabla = pcsv.read_csv(ORIGEN / e["archivo"], convert_options=opciones).select(ESQUEMA.names)
        tabla = tabla.cast(ESQUEMA).replace_schema_metadata(None)
        nombre = e["archivo"].replace(".csv.gz", ".parquet")
        ruta = DESTINO / nombre
        pq.write_table(tabla, ruta, compression="zstd", use_dictionary=True, row_group_size=1 << 20)
        filas, suma = leer_parquet(ruta)
        if (filas, suma) != (e["filas"], e["suma_cantidad"]):
            sys.exit(f"ERROR {nombre}: {filas} filas y suma {suma}, se esperaba {e['filas']} y {e['suma_cantidad']}")
        salida.append({"archivo": nombre, "clave": e["clave"], "filas": filas, "suma_cantidad": suma,
                       "bytes": ruta.stat().st_size, "sha256": P.sha256_archivo(ruta),
                       "origen_csv_gz": {"archivo": e["archivo"], "sha256": e["sha256"]}})
        print(f"\r{i}/{len(origen['particiones'])} {nombre}", end="", flush=True)
    m = {"firma": FIRMA, "esquema": origen["esquema"], "fuente": origen["fuente"],
         "columnas": ESQUEMA.names, "tipos": {c.name: str(c.type) for c in ESQUEMA},
         "compresion": "zstd", "pyarrow": pa.__version__, "origen": origen["origen"],
         "controles": origen["controles"], "total_filas": sum(p["filas"] for p in salida),
         "total_cantidad": sum(p["suma_cantidad"] for p in salida), "particiones": salida}
    (DESTINO / "manifiesto.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    mb_csv = sum(p["bytes"] for p in origen["particiones"]) / 1e6
    mb_pq = sum(p["bytes"] for p in salida) / 1e6
    print(f"\n{len(salida)} particiones, {m['total_filas']:,} filas, suma {m['total_cantidad']:,}"
          f" | csv.gz {mb_csv:.1f} MB -> Parquet {mb_pq:.1f} MB | {time.perf_counter() - inicio:.1f} s")
    return verificar()


def verificar() -> int:
    m = json.loads((DESTINO / "manifiesto.json").read_text(encoding="utf-8"))
    malos = 0
    for e in m["particiones"]:
        ruta = DESTINO / e["archivo"]
        ok = (ruta.stat().st_size == e["bytes"] and P.sha256_archivo(ruta) == e["sha256"]
              and leer_parquet(ruta) == (e["filas"], e["suma_cantidad"]))
        malos += not ok
        if not ok:
            print(f"FALLA {e['archivo']}")
    total = sum(e["filas"] for e in m["particiones"])
    print(f"Verificación: {len(m['particiones']) - malos}/{len(m['particiones'])} OK, {total:,} filas")
    return 1 if malos else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--verificar", action="store_true", help="solo verificar los Parquet existentes")
    sys.exit(verificar() if ap.parse_args().verificar else convertir())
