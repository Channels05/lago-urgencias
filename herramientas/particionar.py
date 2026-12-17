"""Parte un CSV de urgencias (formato largo) en particiones .csv.gz con manifiesto.

    python herramientas/particionar.py datos/crudos/urgencias.csv --esquema region
    python herramientas/particionar.py datos/crudos/urgencias.csv --esquema region-anio
    python herramientas/particionar.py datos/crudos/urgencias.csv --esquema region-semana
    python herramientas/particionar.py --verificar datos/particiones/region

Esquemas (la granularidad es una decisión del experimento E2, ver DECISIONES.md):
  region         una partición por región                       (~17 archivos)
  region-anio    una por región y año                            (~50 archivos)
  region-semana  una por región, año y semana epidemiológica     (miles de archivos)

Cada carpeta de salida lleva `manifiesto.json` con la firma del formato y, por
archivo, sus bytes, SHA-256, filas y suma de `cantidad`. La salida es
reproducible: el mismo CSV de entrada genera exactamente los mismos bytes.

Usa solo la biblioteca estándar, así que la versión del worker y la del
anfitrión verifican igual.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "motor"))
import particiones as P  # noqa: E402

ESQUEMAS = {
    "region": ("region",),
    "region-anio": ("region", "anio"),
    "region-semana": ("region", "anio", "semana"),
}


def slug(texto: str) -> str:
    """'Región de Ñuble' -> 'region-de-nuble' (nombres de archivo seguros)."""
    s = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "sin-nombre"


def particionar(origen: Path, destino: Path, esquema: str) -> dict:
    claves = ESQUEMAS[esquema]
    grupos: dict[tuple, list[list[str]]] = defaultdict(list)
    with open(origen, encoding="utf-8-sig", newline="") as f:
        lector = csv.reader(f)
        columnas = next(lector)
        idx = [columnas.index(c) for c in claves]
        for fila in lector:
            grupos[tuple(fila[i] for i in idx)].append(fila)

    destino.mkdir(parents=True, exist_ok=True)
    for viejo in destino.glob("*.csv.gz"):   # una corrida anterior con otro esquema no debe mezclarse
        viejo.unlink()

    i_cant = columnas.index(P.COLUMNA_CANTIDAD)
    entradas = []
    for clave in sorted(grupos):
        filas = grupos[clave]
        partes = [slug(clave[0])] + [f"{c}" if n != "semana" else f"s{int(c):02d}"
                                     for n, c in zip(claves[1:], clave[1:])]
        nombre = "_".join(partes) + ".csv.gz"
        ruta = destino / nombre
        P.escribir_csv_gz(ruta, columnas, filas)
        entradas.append({
            "archivo": nombre,
            "clave": dict(zip(claves, clave)),
            "filas": len(filas),
            "suma_cantidad": sum(int(f[i_cant]) for f in filas),
            "bytes": ruta.stat().st_size,
            "sha256": P.sha256_archivo(ruta),
        })

    manifiesto = {
        "firma": P.FIRMA,
        "esquema": esquema,
        "columnas": columnas,
        "origen": {"archivo": origen.name, "bytes": origen.stat().st_size,
                   "sha256": P.sha256_archivo(origen)},
        "total_filas": sum(e["filas"] for e in entradas),
        "total_cantidad": sum(e["suma_cantidad"] for e in entradas),
        "particiones": entradas,
    }
    (destino / "manifiesto.json").write_text(
        json.dumps(manifiesto, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return manifiesto


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ruta", type=Path, help="CSV de entrada, o carpeta de particiones con --verificar")
    ap.add_argument("--esquema", choices=ESQUEMAS, default="region")
    ap.add_argument("--salida", type=Path, help="por defecto datos/particiones/<esquema>")
    ap.add_argument("--verificar", action="store_true", help="solo verifica una carpeta ya particionada")
    a = ap.parse_args()

    t0 = time.perf_counter()
    if a.verificar:
        try:
            m = P.verificar_todo(a.ruta)
        except P.ParticionInvalida as e:
            print(f"INVÁLIDA: {e}")
            return 2
        print(f"OK: {len(m['particiones'])} particiones, {m['total_filas']:,} filas, "
              f"{m['total_cantidad']:,} atenciones ({time.perf_counter() - t0:.2f} s)")
        return 0

    salida = a.salida or RAIZ / "datos" / "particiones" / a.esquema
    m = particionar(a.ruta, P.ruta_larga(salida), a.esquema)
    total_bytes = sum(e["bytes"] for e in m["particiones"])
    print(f"{len(m['particiones'])} particiones en {salida} | {m['total_filas']:,} filas | "
          f"{m['total_cantidad']:,} atenciones | {total_bytes / 1e6:.1f} MB comprimido "
          f"(origen {m['origen']['bytes'] / 1e6:.1f} MB) | {time.perf_counter() - t0:.2f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
