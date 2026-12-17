"""Prueba el modo MinIO del motor sin VM: 2 workers en el anfitrión que descargan cada partición desde MinIO.

    python herramientas/lago.py urls --host 127.0.0.1:9100     # antes: manifiesto con URLs para el anfitrión
    python pruebas/probar_minio_local.py                       # 16 particiones (año 2025)
    python pruebas/probar_minio_local.py --anio todos          # las 128 (52,1 M filas)

Escenarios: normal (2 workers) y caída (el worker 2 se cae en su 3.ª tarea). En ambos, el resultado debe ser
completo e idéntico a la referencia con DuckDB sobre el Parquet (herramientas/referencia.py).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "herramientas"))
import referencia  # noqa: E402

TRABAJO = RAIZ / "pruebas" / "trabajo" / "minio"
MANIFIESTO = RAIZ / "datos" / "particiones" / "manifiesto_minio_127.0.0.1_9100.json"
PY = sys.executable


def worker(nombre: str, puerto: int, *extra: str) -> subprocess.Popen:
    log = open(TRABAJO / f"{nombre}.log", "w", encoding="utf-8")
    return subprocess.Popen([PY, str(RAIZ / "motor" / "worker.py"), "--origen", "minio", "--nombre", nombre,
                             "--puerto", str(puerto), "--cache", str(TRABAJO / f"cache_{nombre}"), *extra],
                            stdout=log, stderr=subprocess.STDOUT)


def escenario(nombre: str, manifiesto: Path, archivos: list[str], filtro: dict, caer_en: int | None) -> bool:
    ws = [worker("w1", 9301), worker("w2", 9302, *(["--caer-en", str(caer_en)] if caer_en else []))]
    time.sleep(1.5)
    salida, log = TRABAJO / f"{nombre}.csv", TRABAJO / f"{nombre}_intentos.jsonl"
    log.unlink(missing_ok=True)
    try:
        t0 = time.perf_counter()
        r = subprocess.run([PY, str(RAIZ / "motor" / "coordinator.py"), "--manifiesto", str(manifiesto),
                            "--workers", "w1=127.0.0.1:9301", "w2=127.0.0.1:9302", "--consulta", "serie_semanal",
                            "--filtro", *[f"{k}={v}" for k, v in filtro.items()], "--timeout", "120",
                            "--salida", str(salida), "--log", str(log), "--etiqueta", nombre],
                           capture_output=True, text=True, encoding="utf-8")
        dur = time.perf_counter() - t0
    finally:
        for w in ws:
            w.kill()
    print(r.stdout.rstrip())
    if r.returncode != 0:
        print(r.stderr.rstrip())
        return False
    igual, filas = referencia.comparar(salida, filtro, archivos)
    cab = json.loads(log.read_text(encoding="utf-8").splitlines()[0])
    desc = sum(i.get("segundos_descarga", 0) for i in cab["intentos"] if i["estado"] == "ok")
    proc = sum(i["segundos_proceso"] for i in cab["intentos"] if i["estado"] == "ok")
    print(f"  -> {nombre}: {'IDÉNTICO' if igual else 'DISTINTO'} a DuckDB ({filas} filas) | {dur:.1f} s | "
          f"suma de descargas {desc:.1f} s, de proceso {proc:.1f} s\n")
    return igual


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--anio", default="2025", help="año de las particiones a usar, o 'todos'")
    ap.add_argument("--filtro", default="id_causa=2", help="columna=valor (2 = atenciones respiratorias)")
    a = ap.parse_args()
    TRABAJO.mkdir(parents=True, exist_ok=True)
    m = json.loads(MANIFIESTO.read_text(encoding="utf-8"))
    if a.anio != "todos":
        m["particiones"] = [e for e in m["particiones"] if str(e["clave"]["anio"]) == a.anio]
    manifiesto = TRABAJO / "manifiesto.json.prueba"
    manifiesto.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    archivos = [e["archivo"] for e in m["particiones"]]
    filtro = dict([a.filtro.split("=", 1)])
    print(f"{len(archivos)} particiones, {sum(e['filas'] for e in m['particiones']):,} filas, filtro {filtro}\n")
    ok = [escenario("normal", manifiesto, archivos, filtro, None),
          escenario("caida_w2", manifiesto, archivos, filtro, 3)]
    print("RESUMEN:", "todo OK" if all(ok) else "HAY FALLAS")
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
