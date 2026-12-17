
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import particiones as P

CONSULTAS = ("total", "serie_semanal")
# Columnas del CSV agregado de Visualización (categoria, registro) y de las particiones DEIS
# 2018-2025 hechas por preparar_urgencias.py (id_causa, codigo_region, id_establecimiento).
COLUMNAS_FILTRABLES = ("region", "codigo_region", "tipo_establecimiento", "registro", "categoria", "causa",
                       "id_causa", "id_establecimiento", "grupo_edad", "anio")


class ConsultaInvalida(ValueError):
    pass


def validar(consulta: str, filtro: dict) -> None:
    if consulta not in CONSULTAS:
        raise ConsultaInvalida(f"consulta desconocida {consulta!r}; válidas: {', '.join(CONSULTAS)}")
    if not isinstance(filtro, dict):
        raise ConsultaInvalida("el filtro debe ser un objeto {columna: valor}")
    for col, val in filtro.items():
        if col not in COLUMNAS_FILTRABLES:
            raise ConsultaInvalida(f"no se puede filtrar por {col!r}")
        if not isinstance(val, str):
            raise ConsultaInvalida(f"el valor del filtro {col!r} debe ser texto")


def ejecutar(ruta: Path, consulta: str, filtro: dict) -> tuple[list[list], int, int]:
    validar(consulta, filtro)
    filas = suma_particion = 0
    acumulado: dict[tuple, int] = defaultdict(int)
    condiciones = list(filtro.items())
    for fila in P.leer_filas(ruta):
        cantidad = int(fila[P.COLUMNA_CANTIDAD])
        filas += 1
        suma_particion += cantidad
        if all(fila[c] == v for c, v in condiciones):
            if consulta == "total":
                acumulado[("total",)] += cantidad
            else:  # serie_semanal
                acumulado[(fila["region"], int(fila["anio"]), int(fila["semana"]))] += cantidad
    parcial = [list(k) + [v] for k, v in sorted(acumulado.items())]
    return parcial, filas, suma_particion


def reducir(parciales: list[list[list]]) -> dict[tuple, int]:
    """Reduce: suma los parciales de todas las particiones por clave."""
    total: dict[tuple, int] = defaultdict(int)
    for parcial in parciales:
        for fila in parcial:
            total[tuple(fila[:-1])] += fila[-1]
    return dict(sorted(total.items()))
