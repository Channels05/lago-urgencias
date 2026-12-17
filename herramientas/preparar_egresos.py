"""Resume los egresos hospitalarios del DEIS (2018-2025) por año, región de residencia y grupo de diagnóstico.

    python herramientas/preparar_egresos.py

Los egresos abiertos vienen disociados y solo traen el año, así que no sirven para desfases semanales.
Este resumen anual sirve para validar la pregunta D9: ¿las regiones con más hospitalizaciones
respiratorias desde urgencia tienen más egresos respiratorios en el año?

Grupos de diagnóstico (DIAG1, CIE-10):
  respiratorio         J00-J99 (decisión D7)
  influenza_neumonia   J09-J18
  bronquitis_bronquiolitis J20-J21
  total                todos los egresos

Salida: datos/preparados/egresos_anual_region.csv
  anio, codigo_region, region, grupo, egresos, dias_estada, egresos_menor_1, egresos_1_a_9

Los tramos de edad son de 10 años («menor de un año», «1 a 9», ..., «90 y más»; «*» = oculta), y el
archivo de 2025 trae caracteres dañados de origen («90 y mï¿½s»): los tramos se reconocen por su
comienzo y las regiones por su código, nunca por el nombre.
"""
from __future__ import annotations

import io
import sys
import time
import zipfile
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "herramientas"))
from preparar_urgencias import REGIONES  # noqa: E402

ZIPS = RAIZ / "datos" / "crudos" / "deis" / "zip"
SALIDA = RAIZ / "datos" / "preparados" / "egresos_anual_region.csv"
ANIOS = range(2018, 2026)


def grupos(diag: pd.Series) -> dict[str, pd.Series]:
    d = diag.str.strip().str.upper()
    letra, num = d.str[:1], pd.to_numeric(d.str[1:3], errors="coerce")
    resp = letra.eq("J")
    return {"respiratorio": resp, "influenza_neumonia": resp & num.between(9, 18),
            "bronquitis_bronquiolitis": resp & num.between(20, 21), "total": pd.Series(True, index=d.index)}


def main() -> int:
    t0 = time.perf_counter()
    filas, edades_vistas = [], set()
    for anio in ANIOS:
        z = zipfile.ZipFile(ZIPS / f"EGRESOS_{anio}.zip")
        nombre = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        n_anio = 0
        acumulado = []
        with z.open(nombre) as f:
            for b in pd.read_csv(io.TextIOWrapper(f, encoding="latin-1", newline=""), sep=";", dtype=str,
                                 chunksize=1_000_000, keep_default_na=False):
                b.columns = [c.strip() for c in b.columns]
                n_anio += len(b)
                edades_vistas.update(b["GRUPO_EDAD"].str.strip().unique())
                cod = pd.to_numeric(b["REGION_RESIDENCIA"], errors="coerce").fillna(0).astype(int)
                dias = pd.to_numeric(b["DIAS_ESTADA"], errors="coerce").fillna(0)
                edad = b["GRUPO_EDAD"].str.strip().str.lower()
                # Según el año: tramos de 10 años («menor de un año», «1 a 9») o de 5 años con el primer
                # año dividido en días y meses («menor a 7 días», «7 A 27 DIAS», «28 DIAS A 2 MES»,
                # «2 MESES A MENOS DE 1 AÑO», «1 A 4 AÑOS», «5 A 9 AÑOS»).
                menor1 = edad.str.startswith("menor") | edad.str.contains("dias|días|mes", regex=True)
                de1a9 = edad.isin(["1 a 9", "1 a 4 años", "5 a 9 años"])
                for g, m in grupos(b["DIAG1"]).items():
                    t = pd.DataFrame({"codigo_region": cod[m], "dias": dias[m], "m1": menor1[m], "m9": de1a9[m]})
                    acumulado.append(t.groupby("codigo_region").agg(egresos=("dias", "size"), dias_estada=("dias", "sum"),
                                                                    egresos_menor_1=("m1", "sum"),
                                                                    egresos_1_a_9=("m9", "sum")).assign(grupo=g))
        r = pd.concat(acumulado).groupby(["grupo", "codigo_region"]).sum().reset_index()
        r["anio"] = anio
        filas.append(r)
        resp = int(r.loc[r["grupo"] == "respiratorio", "egresos"].sum())
        print(f"{anio}: {n_anio:,} egresos, {resp:,} respiratorios ({100 * resp / n_anio:.1f} %) "
              f"{time.perf_counter() - t0:.0f} s", flush=True)
    out = pd.concat(filas)
    out["region"] = out["codigo_region"].map(REGIONES).fillna("Sin región / extranjero")
    out = out[["anio", "codigo_region", "region", "grupo", "egresos", "dias_estada", "egresos_menor_1", "egresos_1_a_9"]]
    out["dias_estada"] = out["dias_estada"].astype(int)
    for c in ("egresos_menor_1", "egresos_1_a_9"):
        out[c] = out[c].astype(int)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    out.sort_values(["anio", "grupo", "codigo_region"]).to_csv(SALIDA, index=False)
    print(f"Grupos de edad vistos: {sorted(edades_vistas)}")
    print(f"Salida: {SALIDA.relative_to(RAIZ)} ({len(out)} filas)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
