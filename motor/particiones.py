"""Formato de las particiones y su verificación (lo usan el anfitrión y los workers).

Solo usa la biblioteca estándar: tiene que correr en las VM Alpine de 256 MB,
donde no hay pandas ni pyarrow.

Idea tomada de la Guía 1: leer un disco sin la etapa 2 no daba error, solo
traía ceros, y por eso la etapa 2 lleva la firma `ETP2`. Con los datos pasa
lo mismo: una partición truncada o cambiada se puede leer sin error y dar un
resultado equivocado. Por eso cada conjunto de particiones lleva un
manifiesto con una firma, y cada archivo su SHA-256, su número de filas y la
suma de `cantidad`. El worker verifica antes de procesar.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import os
from pathlib import Path

FIRMA = "PFURG1"            # versión 1 del formato de particiones del proyecto
COLUMNA_CANTIDAD = "cantidad"


class ParticionInvalida(Exception):
    pass


def ruta_larga(ruta: Path) -> Path:
    """En Windows, permite rutas de más de 260 caracteres (prefijo \\\\?\\).

    Con el esquema region-semana hay miles de archivos y la ruta completa
    puede pasar el límite (el mismo problema del gcc de MSYS2 en la Guía 1).
    En Linux (las VM) devuelve la ruta tal cual.
    """
    if os.name != "nt":
        return ruta
    texto = os.path.abspath(ruta)
    return Path(texto if texto.startswith("\\\\?\\") else "\\\\?\\" + texto)


def sha256_archivo(ruta: Path, bloque: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        while datos := f.read(bloque):
            h.update(datos)
    return h.hexdigest()


def leer_filas(ruta: Path):
    """Itera las filas (dict) de una partición .csv.gz."""
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


def contar(ruta: Path) -> tuple[int, int]:
    """Devuelve (filas, suma de cantidad) de una partición .csv.gz."""
    filas = suma = 0
    for fila in leer_filas(ruta):
        filas += 1
        suma += int(fila[COLUMNA_CANTIDAD])
    return filas, suma


def cargar_manifiesto(carpeta: Path) -> dict:
    ruta = carpeta / "manifiesto.json"
    if not ruta.exists():
        raise ParticionInvalida(f"no existe {ruta}")
    m = json.loads(ruta.read_text(encoding="utf-8"))
    if m.get("firma") != FIRMA:
        raise ParticionInvalida(f"firma {m.get('firma')!r}; se esperaba {FIRMA!r}")
    return m


def verificar_particion(carpeta: Path, entrada: dict, profunda: bool = True) -> None:
    """Lanza ParticionInvalida si el archivo no calza con su entrada del manifiesto.

    profunda=False solo compara tamaño y SHA-256; profunda=True además
    recuenta filas y suma de cantidad (detecta un manifiesto mal generado).
    """
    ruta = carpeta / entrada["archivo"]
    if not ruta.exists():
        raise ParticionInvalida(f"{entrada['archivo']}: no existe")
    if ruta.stat().st_size != entrada["bytes"]:
        raise ParticionInvalida(f"{entrada['archivo']}: tamaño {ruta.stat().st_size} != {entrada['bytes']}")
    if sha256_archivo(ruta) != entrada["sha256"]:
        raise ParticionInvalida(f"{entrada['archivo']}: SHA-256 no coincide (archivo alterado o truncado)")
    if profunda:
        try:
            filas, suma = contar(ruta)
        except (OSError, EOFError, ValueError, KeyError, gzip.BadGzipFile) as e:
            raise ParticionInvalida(f"{entrada['archivo']}: no se puede leer ({e})") from None
        if (filas, suma) != (entrada["filas"], entrada["suma_cantidad"]):
            raise ParticionInvalida(
                f"{entrada['archivo']}: {filas} filas / suma {suma}; el manifiesto dice "
                f"{entrada['filas']} / {entrada['suma_cantidad']}")


def verificar_todo(carpeta: Path, profunda: bool = True) -> dict:
    """Verifica todas las particiones y los totales. Devuelve el manifiesto."""
    carpeta = ruta_larga(carpeta)
    m = cargar_manifiesto(carpeta)
    for e in m["particiones"]:
        verificar_particion(carpeta, e, profunda)
    filas = sum(e["filas"] for e in m["particiones"])
    suma = sum(e["suma_cantidad"] for e in m["particiones"])
    if (filas, suma) != (m["total_filas"], m["total_cantidad"]):
        raise ParticionInvalida("los totales del manifiesto no calzan con la suma de las particiones")
    return m


def escribir_csv_gz(ruta: Path, columnas: list[str], filas: list[list[str]]) -> None:
    """Escribe un .csv.gz reproducible: mismo contenido -> mismos bytes (mtime=0)."""
    texto = io.StringIO(newline="")
    w = csv.writer(texto, lineterminator="\n")
    w.writerow(columnas)
    w.writerows(filas)
    with open(ruta, "wb") as bruto, gzip.GzipFile(filename="", mode="wb", fileobj=bruto, mtime=0) as gz:
        gz.write(texto.getvalue().encode("utf-8"))
