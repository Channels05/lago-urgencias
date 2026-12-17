"""Prepara las atenciones de urgencia del DEIS (2018-2025) como particiones región-año verificadas.

    python herramientas/preparar_urgencias.py
    python herramientas/preparar_urgencias.py --anios 2024 2025      # prueba rápida

Lee cada CSV directo desde su ZIP (`;`, latin-1), en bloques, sin descomprimir a disco:
  1. Región de cada establecimiento: solo 2023-2025 traen `CodigoRegion`. Para 2018-2022 se asigna por
     `IdEstablecimiento` (visto en 2023-2025) y, si no aparece, por su servicio de salud (prefijo del id,
     p. ej. «18-826» -> 18), que pertenece a una sola región. Se usa la región actual del establecimiento
     también en años anteriores (Ñuble se creó en 2018: sus establecimientos quedan en Ñuble todo el período).
  2. Formato largo: una fila por establecimiento, día, causa y grupo de edad, sin las celdas en cero.
     Columnas: anio, semana, fecha, region, codigo_region, id_establecimiento, tipo_establecimiento,
     id_causa, causa, grupo_edad, cantidad.
  3. Escribe una partición .csv.gz por región y año (streaming, gzip reproducible) y el manifiesto con
     la firma PFURG1, igual que particionar.py, así que el motor y el clúster la usan sin cambios.

Validaciones: la suma de `cantidad` de cada año debe ser igual a la suma de la columna `Total` del
original; se guarda la tabla de causas por año (para comprobar que los códigos no cambian de sentido)
y cuántas filas se asignaron a región por cada método.

Salidas: datos/particiones/urgencias-region-anio/ (particiones + manifiesto.json) y
datos/preparados/urgencias_causas_por_anio.csv, urgencias_asignacion_region.csv
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import re
import sys
import time
import unicodedata
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "motor"))
import particiones as P  # noqa: E402

ZIPS = RAIZ / "datos" / "crudos" / "deis" / "zip"
SALIDA = RAIZ / "datos" / "particiones" / "urgencias-region-anio"
PREPARADOS = RAIZ / "datos" / "preparados"
ANIOS = list(range(2018, 2026))
EDADES = {"Menores_1": "menor de 1", "De_1_a_4": "1 a 4", "De_5_a_14": "5 a 14",
          "De_15_a_64": "15 a 64", "De_65_y_mas": "65 y más"}
REGIONES = {1: "Tarapacá", 2: "Antofagasta", 3: "Atacama", 4: "Coquimbo", 5: "Valparaíso",
            6: "O'Higgins", 7: "Maule", 8: "Biobío", 9: "La Araucanía", 10: "Los Lagos", 11: "Aysén",
            12: "Magallanes", 13: "Metropolitana", 14: "Los Ríos", 15: "Arica y Parinacota", 16: "Ñuble"}
COLUMNAS = ["anio", "semana", "fecha", "region", "codigo_region", "id_establecimiento",
            "tipo_establecimiento", "id_causa", "causa", "grupo_edad", "cantidad"]
BLOQUE = 1_000_000


def slug(texto: str) -> str:
    s = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def leer(anio: int, **kw):
    """Itera bloques del CSV del año, leído directo desde el ZIP."""
    z = zipfile.ZipFile(ZIPS / f"AtencionesUrgencia{anio}.zip")
    nombre = next(n for n in z.namelist() if n.lower().endswith(".csv"))
    with z.open(nombre) as f:
        yield from pd.read_csv(io.TextIOWrapper(f, encoding="latin-1", newline=""), sep=";", dtype=str,
                               chunksize=BLOQUE, keep_default_na=False, **kw)


def mapa_regiones(anios_con_region: list[int]) -> tuple[dict, dict]:
    por_est: dict[str, Counter] = defaultdict(Counter)
    for anio in anios_con_region:
        for b in leer(anio, usecols=["IdEstablecimiento", "CodigoRegion"]):
            b = b[b["CodigoRegion"].str.strip() != ""]
            for (est, reg), n in b.groupby(["IdEstablecimiento", "CodigoRegion"]).size().items():
                por_est[est.strip()][int(reg)] += n
    establecimiento = {e: c.most_common(1)[0][0] for e, c in por_est.items()}
    por_servicio: dict[str, Counter] = defaultdict(Counter)
    for e, r in establecimiento.items():
        por_servicio[e.split("-")[0]][r] += 1
    servicio = {s: c.most_common(1)[0][0] for s, c in por_servicio.items()}
    return establecimiento, servicio


class Escritor:
    """Un .csv.gz por (región, año), escrito en streaming y reproducible (mtime = 0)."""

    def __init__(self, carpeta: Path):
        self.carpeta, self.abiertos, self.filas, self.suma, self.clave = carpeta, {}, Counter(), Counter(), {}

    def escribir(self, nombre: str, clave: dict, df: pd.DataFrame) -> None:
        if nombre not in self.abiertos:
            bruto = open(self.carpeta / nombre, "wb")
            gz = gzip.GzipFile(filename="", mode="wb", fileobj=bruto, mtime=0, compresslevel=6)
            texto = io.TextIOWrapper(gz, encoding="utf-8", newline="")
            texto.write(",".join(COLUMNAS) + "\n")
            self.abiertos[nombre] = (bruto, gz, texto)
            self.clave[nombre] = clave
        df.to_csv(self.abiertos[nombre][2], header=False, index=False, lineterminator="\n")
        self.filas[nombre] += len(df)
        self.suma[nombre] += int(df["cantidad"].sum())

    def cerrar(self) -> list[dict]:
        entradas = []
        for nombre, (bruto, gz, texto) in sorted(self.abiertos.items()):
            texto.close()
            bruto.close()
            ruta = self.carpeta / nombre
            entradas.append({"archivo": nombre, "clave": self.clave[nombre], "filas": self.filas[nombre],
                             "suma_cantidad": self.suma[nombre], "bytes": ruta.stat().st_size,
                             "sha256": P.sha256_archivo(ruta)})
        self.abiertos = {}
        return entradas


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--anios", nargs="+", type=int, default=ANIOS)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    a = ap.parse_args()

    t0 = time.perf_counter()
    salida = P.ruta_larga(a.salida)
    salida.mkdir(parents=True, exist_ok=True)
    for viejo in salida.glob("*.csv.gz"):
        viejo.unlink()
    PREPARADOS.mkdir(parents=True, exist_ok=True)

    print("1/3 Región por establecimiento (2023-2025) ...", flush=True)
    establecimiento, servicio = mapa_regiones([y for y in (2023, 2024, 2025)])
    print(f"    {len(establecimiento)} establecimientos, {len(servicio)} servicios de salud "
          f"({time.perf_counter() - t0:.0f} s)", flush=True)

    causas, metodos, entradas = Counter(), Counter(), []
    controles = []
    for anio in a.anios:
        t1 = time.perf_counter()
        esc = Escritor(salida)
        total_original = 0
        for b in leer(anio):
            b.columns = [c.strip() for c in b.columns]
            est = b["IdEstablecimiento"].str.strip()
            if "CodigoRegion" in b.columns:
                cod = pd.to_numeric(b["CodigoRegion"], errors="coerce")
                metodo = pd.Series("columna", index=b.index).where(cod.notna(), "")
            else:
                cod = pd.Series(float("nan"), index=b.index)
                metodo = pd.Series("", index=b.index)
            falta = cod.isna()
            cod[falta] = est[falta].map(establecimiento)
            metodo[falta & cod.notna()] = "establecimiento"
            falta = cod.isna()
            cod[falta] = est[falta].str.split("-").str[0].map(servicio)
            metodo[falta & cod.notna()] = "servicio"
            metodo[cod.isna()] = "sin_region"
            for m, n in metodo.value_counts().items():
                metodos[(anio, m)] += int(n)

            total_original += int(pd.to_numeric(b["Total"]).sum())
            base = pd.DataFrame({
                "anio": anio,
                "semana": pd.to_numeric(b["semana"]).astype(int),
                "fecha": pd.to_datetime(b["fecha"], format="%d/%m/%Y").dt.strftime("%Y-%m-%d"),
                "codigo_region": cod.fillna(0).astype(int),
                "id_establecimiento": est,
                "tipo_establecimiento": b["GLOSATIPOESTABLECIMIENTO"].str.strip(),
                "id_causa": pd.to_numeric(b["IdCausa"]).astype(int),
                "causa": b["GlosaCausa"].str.strip().str.replace(r"\s+", " ", regex=True),
            })
            base["region"] = base["codigo_region"].map(REGIONES).fillna("Sin región")
            for (ic, gl), n in base.groupby(["id_causa", "causa"]).size().items():
                causas[(anio, ic, gl)] += n
            largos = []
            for col, grupo in EDADES.items():
                v = pd.to_numeric(b[col]).astype(int)
                m = v > 0
                if m.any():
                    largos.append(base[m].assign(grupo_edad=grupo, cantidad=v[m]))
            largo = pd.concat(largos)[COLUMNAS]
            for cr, g in largo.groupby("codigo_region", sort=True):
                nombre = f"{cr:02d}-{slug(REGIONES.get(cr, 'sin region'))}_{anio}.csv.gz"
                esc.escribir(nombre, {"region": REGIONES.get(cr, "Sin región"), "codigo_region": int(cr),
                                      "anio": anio}, g)
        nuevas = esc.cerrar()
        suma = sum(e["suma_cantidad"] for e in nuevas)
        controles.append({"anio": anio, "total_original": total_original, "suma_particiones": suma,
                          "filas": sum(e["filas"] for e in nuevas)})
        estado = "OK" if suma == total_original else "DISTINTO"
        print(f"2/3 {anio}: {len(nuevas)} particiones, {controles[-1]['filas']:,} filas, {suma:,} atenciones "
              f"(original {total_original:,}: {estado}) {time.perf_counter() - t1:.0f} s", flush=True)
        if suma != total_original:
            raise SystemExit(f"ERROR: la suma de {anio} no calza con el original")
        entradas += nuevas

    origen = [{"archivo": f"AtencionesUrgencia{y}.zip",
               "sha256": hashlib.sha256((ZIPS / f"AtencionesUrgencia{y}.zip").read_bytes()).hexdigest()}
              for y in a.anios]
    manifiesto = {"firma": P.FIRMA, "esquema": "region-anio", "fuente": "DEIS Atenciones de Urgencia",
                  "columnas": COLUMNAS, "origen": origen, "controles": controles,
                  "total_filas": sum(e["filas"] for e in entradas),
                  "total_cantidad": sum(e["suma_cantidad"] for e in entradas), "particiones": entradas}
    (salida / "manifiesto.json").write_text(json.dumps(manifiesto, ensure_ascii=False, indent=1) + "\n",
                                            encoding="utf-8")

    with open(PREPARADOS / "urgencias_causas_por_anio.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["anio", "id_causa", "causa", "filas_originales"])
        w.writerows([y, ic, gl, n] for (y, ic, gl), n in sorted(causas.items()))
    with open(PREPARADOS / "urgencias_asignacion_region.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["anio", "metodo", "filas_originales"])
        w.writerows([y, m, n] for (y, m), n in sorted(metodos.items()))
    total_bytes = sum(e["bytes"] for e in entradas)
    print(f"3/3 {len(entradas)} particiones | {manifiesto['total_filas']:,} filas | "
          f"{manifiesto['total_cantidad']:,} atenciones | {total_bytes / 1e6:.0f} MB | "
          f"{time.perf_counter() - t0:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
