"""E1 — Formato de las particiones: CSV vs CSV.gz vs Parquet (snappy y zstd).

    python experimentos/E1_formato/experimento_e1.py              # anfitrión + VM nodo1
    python experimentos/E1_formato/experimento_e1.py --sin-vm     # solo anfitrión

Pregunta: ¿cuánto se gana en tamaño y en tiempo de lectura con cada formato?
Viene de la Guía 1: un PNG no son píxeles, hay que decodificarlo antes de usarlo.
Aquí, comprimir ahorra disco y red, pero hay que descomprimir en cada lectura.

Se parte el CSV por región (17 archivos) en cada formato y se mide:
  - bytes totales y tiempo de escritura (anfitrión)
  - tiempo de leer + consulta serie_semanal (categoria = Respiratoria) con tres lectores:
      stdlib   csv de la biblioteca estándar, fila por fila (lo que hace el worker en la VM)
      pandas   read_csv / read_parquet + groupby
      duckdb   SQL directo sobre los archivos
  - en la VM nodo1 (1 vCPU, 256 MB): stdlib con CSV y CSV.gz (no hay pyarrow ni pandas)
Todas las combinaciones deben dar exactamente el mismo resultado (se comprueba).

Salida: resultados/E1_formato.csv (una fila por medición) y evidencias/E1_<fecha>.log
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import shlex
import shutil
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import duckdb
import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "motor"))
sys.path.insert(0, str(RAIZ / "cluster"))
import particiones as P  # noqa: E402

CSV_ORIGEN = RAIZ / "datos" / "crudos" / "urgencias_chile_2024_2026.csv"
DESTINO = RAIZ / "datos" / "e1"
SALIDA = RAIZ / "resultados" / "E1_formato.csv"
FORMATOS = {"csv": ".csv", "csv.gz": ".csv.gz", "parquet-snappy": ".parquet", "parquet-zstd": ".parquet"}
FILTRO = ("categoria", "Respiratoria")

# Script que corre dentro de la VM: lectura con la biblioteca estándar, igual que el worker
EN_VM = r'''
import csv, gzip, json, sys, time, glob
from collections import defaultdict
def leer(carpeta, abrir):
    acc = defaultdict(int)
    for ruta in sorted(glob.glob(carpeta + "/*")):
        with abrir(ruta) as f:
            for fila in csv.DictReader(f):
                if fila["categoria"] == "Respiratoria":
                    acc[(fila["region"], int(fila["anio"]), int(fila["semana"]))] += int(fila["cantidad"])
    return acc
abrir = {"csv": lambda r: open(r, encoding="utf-8", newline=""),
         "csv.gz": lambda r: gzip.open(r, "rt", encoding="utf-8", newline="")}
fmt, reps = sys.argv[1], int(sys.argv[2])
for rep in range(1, reps + 1):
    t0 = time.perf_counter(); acc = leer("/home/alumno/e1/" + fmt, abrir[fmt]); t = time.perf_counter() - t0
    print(json.dumps({"formato": fmt, "rep": rep, "segundos": t, "filas_resultado": len(acc), "suma": sum(acc.values())}))
'''


def escribir_formatos(df: pd.DataFrame, reps: int, filas: list) -> None:
    if DESTINO.exists():
        shutil.rmtree(DESTINO)
    for fmt, ext in FORMATOS.items():
        for rep in range(1, reps + 1):
            carpeta = DESTINO / fmt
            if carpeta.exists():
                shutil.rmtree(carpeta)
            carpeta.mkdir(parents=True)
            t0 = time.perf_counter()
            for region, g in df.groupby("region", sort=True):
                base = carpeta / region_slug(region)
                if fmt == "csv":
                    g.to_csv(base.with_name(base.name + ext), index=False)
                elif fmt == "csv.gz":
                    # mismo escritor que las particiones del proyecto (gzip reproducible, mtime = 0)
                    P.escribir_csv_gz(base.with_name(base.name + ext), list(g.columns),
                                      g.astype(str).values.tolist())
                else:
                    g.to_parquet(base.with_name(base.name + ext), index=False,
                                 compression=fmt.split("-")[1])
            t = time.perf_counter() - t0
            total = sum(p.stat().st_size for p in carpeta.iterdir())
            filas.append({"entorno": "anfitrion", "formato": fmt, "lector": "escritura", "rep": rep,
                          "segundos": t, "bytes": total, "archivos": len(list(carpeta.iterdir()))})


def region_slug(texto: str) -> str:
    import re
    import unicodedata
    s = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def leer_stdlib(carpeta: Path, fmt: str) -> dict:
    acc: dict = defaultdict(int)
    for ruta in sorted(carpeta.iterdir()):
        f = gzip.open(ruta, "rt", encoding="utf-8", newline="") if fmt == "csv.gz" \
            else open(ruta, encoding="utf-8", newline="")
        with f:
            for fila in csv.DictReader(f):
                if fila[FILTRO[0]] == FILTRO[1]:
                    acc[(fila["region"], int(fila["anio"]), int(fila["semana"]))] += int(fila["cantidad"])
    return dict(acc)


def leer_pandas(carpeta: Path, fmt: str) -> dict:
    lector = pd.read_parquet if fmt.startswith("parquet") else pd.read_csv
    df = pd.concat([lector(r) for r in sorted(carpeta.iterdir())], ignore_index=True)
    g = df[df[FILTRO[0]] == FILTRO[1]].groupby(["region", "anio", "semana"])["cantidad"].sum()
    return {(r, int(a), int(s)): int(v) for (r, a, s), v in g.items()}


def leer_duckdb(carpeta: Path, fmt: str) -> dict:
    patron = str(carpeta / "*").replace("\\", "/")
    fuente = f"read_parquet('{patron}')" if fmt.startswith("parquet") else f"read_csv('{patron}', header=true)"
    filas = duckdb.sql(f"SELECT region, anio, semana, SUM(cantidad) FROM {fuente} "
                       f"WHERE {FILTRO[0]} = '{FILTRO[1]}' GROUP BY ALL").fetchall()
    return {(r, int(a), int(s)): int(v) for r, a, s, v in filas}


def medir_anfitrion(reps: int, filas: list, log) -> None:
    referencia = None
    for fmt in FORMATOS:
        carpeta = DESTINO / fmt
        lectores = {"pandas": leer_pandas, "duckdb": leer_duckdb}
        if fmt.startswith("csv"):
            lectores = {"stdlib": leer_stdlib} | lectores
        for nombre, lector in lectores.items():
            lector(carpeta, fmt)   # calentamiento (carga de la librería, caché del disco): no se cuenta
            for rep in range(1, reps + 1):
                t0 = time.perf_counter()
                r = lector(carpeta, fmt)
                t = time.perf_counter() - t0
                referencia = referencia or r
                if r != referencia:
                    raise SystemExit(f"ERROR: {fmt}/{nombre} da un resultado distinto")
                filas.append({"entorno": "anfitrion", "formato": fmt, "lector": nombre, "rep": rep,
                              "segundos": t, "bytes": "", "archivos": ""})
            med = sorted(f["segundos"] for f in filas if (f["formato"], f["lector"]) == (fmt, nombre))
            log(f"  anfitrión {fmt:15s} {nombre:7s} mediana {med[len(med) // 2]:.3f} s")
    log(f"  los {len(FORMATOS)} formatos y 3 lectores dan el mismo resultado ({len(referencia)} filas)")


def medir_vm(reps: int, filas: list, log) -> None:
    import ejecutar_cluster as EC
    nodo = "nodo1"
    EC.ssh(nodo, "rm -rf /home/alumno/e1 && mkdir -p /home/alumno/e1/csv /home/alumno/e1/csv.gz")
    for fmt in ("csv", "csv.gz"):
        EC.scp_a(nodo, sorted((DESTINO / fmt).iterdir()), f"/home/alumno/e1/{fmt}/")
    script = DESTINO / "e1_vm.py"
    script.write_text(EN_VM, encoding="utf-8")
    EC.scp_a(nodo, [script], "/home/alumno/e1/")
    sumas = set()
    for fmt in ("csv", "csv.gz"):
        r = EC.ssh(nodo, f"cd /home/alumno/e1 && python3 e1_vm.py {shlex.quote(fmt)} {reps}", timeout=900)
        for linea in r.stdout.splitlines():
            d = json.loads(linea)
            sumas.add((d["filas_resultado"], d["suma"]))
            filas.append({"entorno": "vm_nodo1", "formato": fmt, "lector": "stdlib", "rep": d["rep"],
                          "segundos": d["segundos"], "bytes": "", "archivos": ""})
        med = sorted(f["segundos"] for f in filas if (f["entorno"], f["formato"]) == ("vm_nodo1", fmt))
        log(f"  VM nodo1  {fmt:15s} stdlib  mediana {med[len(med) // 2]:.3f} s")
    EC.ssh(nodo, "rm -rf /home/alumno/e1")
    log(f"  resultado en la VM: {sumas}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repeticiones", type=int, default=5)
    ap.add_argument("--sin-vm", action="store_true")
    a = ap.parse_args()

    (RAIZ / "evidencias").mkdir(exist_ok=True)
    ruta_log = RAIZ / "evidencias" / f"E1_{datetime.now():%Y%m%d_%H%M}.log"
    flog = ruta_log.open("w", encoding="utf-8")

    def log(t: str) -> None:
        print(t, flush=True)
        flog.write(t + "\n")
        flog.flush()

    log(f"E1 formato | {a.repeticiones} repeticiones | {datetime.now():%Y-%m-%d %H:%M}")
    df = pd.read_csv(CSV_ORIGEN, encoding="utf-8-sig")
    filas: list[dict] = []
    escribir_formatos(df, a.repeticiones, filas)
    for fmt in FORMATOS:
        b = [f["bytes"] for f in filas if f["formato"] == fmt and f["lector"] == "escritura"][0]
        log(f"  {fmt:15s} {b / 1e6:7.2f} MB")
    medir_anfitrion(a.repeticiones, filas, log)
    if not a.sin_vm:
        medir_vm(a.repeticiones, filas, log)

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    with SALIDA.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["entorno", "formato", "lector", "rep", "segundos", "bytes", "archivos"])
        w.writeheader()
        w.writerows(filas)
    log(f"Resultados: {SALIDA.relative_to(RAIZ)} | evidencia: {ruta_log.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
