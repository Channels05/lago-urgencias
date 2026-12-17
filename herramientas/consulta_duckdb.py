"""La misma consulta del clúster, pero con DuckDB leyendo el Parquet desde MinIO (para comparar en vivo).

    python herramientas/consulta_duckdb.py              # los 8 años (52,1 M filas)
    python herramientas/consulta_duckdb.py --anio 2025  # solo 2025, como la versión corta del clúster

Consulta: serie semanal de atenciones respiratorias (id_causa = 2) por región, año y semana.
"""
import argparse
import sys
import time
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lago  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--anio", type=int)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")

env = lago.leer_env()
c = duckdb.connect()
c.execute("LOAD httpfs")
c.execute(f"""CREATE SECRET (TYPE s3, KEY_ID '{env['MINIO_ROOT_USER']}', SECRET '{env['MINIO_ROOT_PASSWORD']}',
    ENDPOINT '127.0.0.1:9100', URL_STYLE 'path', USE_SSL false, REGION 'us-east-1')""")
patron = f"*_{a.anio}.parquet" if a.anio else "*.parquet"
t0 = time.perf_counter()
filas, suma, leidas = c.execute(f"""
    WITH serie AS (SELECT region, anio, semana, sum(cantidad) AS cantidad
                   FROM read_parquet('s3://{lago.BUCKET}/urgencias/parquet/region-anio/{patron}')
                   WHERE id_causa = 2 GROUP BY ALL)
    SELECT count(*), sum(cantidad),
           (SELECT count(*) FROM read_parquet('s3://{lago.BUCKET}/urgencias/parquet/region-anio/{patron}'))
    FROM serie""").fetchone()
t = time.perf_counter() - t0
print(f"DuckDB desde MinIO ({a.anio or '2018-2025'}): {leidas:,} filas leídas -> {filas:,} filas de resultado, "
      f"suma {suma:,} | {t:.2f} s".replace(",", "."))
