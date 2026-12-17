"""E2 — Granularidad de las particiones: por región, región-año o región-semana.

    python experimentos/E2_granularidad/experimento_e2.py        (con el clúster encendido)

Pregunta: ¿pocas particiones grandes o muchas chicas? Viene de la Guía 2
(experimentos B y C: con 240 particiones Dask fue más lento que con 4).

Para cada esquema se mide:
  - en el anfitrión: tiempo de particionar (3 repeticiones), número de archivos y bytes
  - en el clúster: consulta serie_semanal (categoria = Respiratoria), escenario local (p = 1, nodo0)
    y distribuido (p = 2, nodo1 + nodo2), alternados, --repeticiones veces cada uno
Todas las corridas se comparan con Pandas.

Salida: resultados/E2_particionado.csv, resultados/E2_cluster.jsonl y evidencias/E2_<fecha>.log
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PY = sys.executable
CSV_ORIGEN = RAIZ / "datos" / "crudos" / "urgencias_chile_2024_2026.csv"
ESQUEMAS = ["region", "region-anio", "region-semana"]
CLUSTER = RAIZ / "cluster" / "ejecutar_cluster.py"


def correr(*args: str, timeout: float = 1800) -> subprocess.CompletedProcess:
    return subprocess.run([PY, *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, cwd=RAIZ)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repeticiones", type=int, default=5)
    ap.add_argument("--esquemas", nargs="+", default=ESQUEMAS)
    a = ap.parse_args()

    ruta_log = RAIZ / "evidencias" / f"E2_{datetime.now():%Y%m%d_%H%M}.log"
    flog = ruta_log.open("w", encoding="utf-8")

    def log(t: str) -> None:
        print(t, flush=True)
        flog.write(t + "\n")
        flog.flush()

    salida_part = RAIZ / "resultados" / "E2_particionado.csv"
    salida_cluster = RAIZ / "resultados" / "E2_cluster.jsonl"
    salida_cluster.unlink(missing_ok=True)
    filas = []
    log(f"E2 granularidad | {a.repeticiones} repeticiones | {datetime.now():%Y-%m-%d %H:%M}")
    for esquema in a.esquemas:
        for rep in range(1, 4):
            t0 = time.perf_counter()
            r = correr("herramientas/particionar.py", str(CSV_ORIGEN), "--esquema", esquema)
            t = time.perf_counter() - t0
            if r.returncode:
                raise SystemExit(r.stdout + r.stderr)
            m = json.loads((RAIZ / "datos" / "particiones" / esquema / "manifiesto.json").read_text(encoding="utf-8"))
            filas.append({"esquema": esquema, "rep": rep, "segundos_particionar": t,
                          "archivos": len(m["particiones"]), "bytes": sum(e["bytes"] for e in m["particiones"])})
        log(f"  {esquema:14s} {filas[-1]['archivos']:5d} archivos, {filas[-1]['bytes'] / 1e6:.2f} MB, "
            f"particionar mediana {sorted(f['segundos_particionar'] for f in filas[-3:])[1]:.1f} s")

        r = correr(str(CLUSTER), "desplegar", "--esquema", esquema)
        if r.returncode:
            raise SystemExit(r.stdout + r.stderr)
        log("    " + r.stdout.strip().splitlines()[-2].strip())
        for rep in range(1, a.repeticiones + 1):
            for escenario in ("local", "distribuido"):
                r = correr(str(CLUSTER), "correr", "--escenario", escenario, "--filtro", "categoria=Respiratoria",
                           "--etiqueta", f"e2_{esquema}_{escenario}", "--resumen-json", str(salida_cluster))
                ultima = json.loads(salida_cluster.read_text(encoding="utf-8").splitlines()[-1])
                log(f"    rep {rep} {escenario:11s} t_total {ultima['t_total']:7.3f} s | "
                    f"{'idéntico' if ultima['igual_a_pandas'] else 'DISTINTO'} | código {r.returncode}")

    with salida_part.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    log(f"Resultados: {salida_part.relative_to(RAIZ)}, {salida_cluster.relative_to(RAIZ)} | "
        f"evidencia: {ruta_log.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
