"""Referencia independiente del motor: la misma serie semanal calculada con DuckDB sobre el Parquet.

El motor (worker/coordinator) lee .csv.gz con la biblioteca estándar; esta referencia lee los Parquet con DuckDB,
así que no comparten código ni formato. Se usa para comprobar que el resultado distribuido es idéntico.

    from referencia import serie_semanal
    df = serie_semanal({"id_causa": "2"}, ["01-tarapaca_2025.csv.gz", ...])   # None = todas las particiones
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
PARQUET = RAIZ / "datos" / "particiones" / "urgencias-region-anio-parquet"


def serie_semanal(filtro: dict, archivos_csv: list[str] | None = None) -> pd.DataFrame:
    if archivos_csv is None:
        rutas = [str(PARQUET / "*.parquet")]
    else:
        rutas = [str(PARQUET / a.replace(".csv.gz", ".parquet")) for a in archivos_csv]
    rutas = [r.replace("\\", "/") for r in rutas]
    donde = " AND ".join(f"CAST({c} AS VARCHAR) = ?" for c in filtro) or "TRUE"
    sql = (f"SELECT region, anio::BIGINT AS anio, semana::BIGINT AS semana, sum(cantidad)::BIGINT AS cantidad "
           f"FROM read_parquet(?) WHERE {donde} GROUP BY ALL ORDER BY region, anio, semana")
    return duckdb.connect().execute(sql, [rutas, *filtro.values()]).df()


def comparar(csv_motor: Path, filtro: dict, archivos_csv: list[str] | None = None) -> tuple[bool, int]:
    """¿El CSV que escribió el coordinador es idéntico a la referencia? Devuelve (igual, filas)."""
    r = pd.read_csv(csv_motor, encoding="utf-8").astype({"anio": "int64", "semana": "int64", "cantidad": "int64"})
    r = r.sort_values(["region", "anio", "semana"]).reset_index(drop=True)
    ref = serie_semanal(filtro, archivos_csv).sort_values(["region", "anio", "semana"]).reset_index(drop=True)
    return r.equals(ref), len(r)
