"""Pruebas del motor en el anfitrión, sin VM: workers locales en 127.0.0.1.

    python pruebas/probar_local.py
    python pruebas/probar_local.py --esquema region-anio --csv datos/crudos/urgencias_chile_2024_2026.csv

Comprueba que el resultado distribuido es idéntico al de Pandas y que el
coordinador sobrevive a las fallas:
  1. normal               3 workers, réplica 2
  2. local                referencia secuencial (p = 1)
  3. total                consulta `total` sin filtro = total del manifiesto
  4. worker caído         nodo2 se cae a mitad de la consulta
  5. worker congelado     nodo1 se duerme más que el timeout
  6. partición corrupta   una réplica de nodo3 tiene un byte cambiado
  7. sin réplica          réplica 1 y un worker caído -> debe dar INCOMPLETO

Las simulaciones de caída y congelamiento usan las opciones de prueba del
worker (--caer-en, --congelar-en). En el clúster QEMU se repiten de verdad
(detener la VM, `stop` en el monitor de QEMU): experimento E4.
"""
from __future__ import annotations

import argparse
import json
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "motor"))
import particiones as P  # noqa: E402

PY = sys.executable
TRABAJO = RAIZ / "pruebas" / "trabajo"
PUERTOS = {"nodo1": 9201, "nodo2": 9202, "nodo3": 9203}   # 9100-9101 son de MinIO (compose.yaml)
FILTRO = {"categoria": "Respiratoria"}


def esperar_puerto(puerto: int, limite: float = 10.0) -> None:
    fin = time.time() + limite
    while time.time() < fin:
        try:
            with socket.create_connection(("127.0.0.1", puerto), timeout=0.5):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError(f"el worker del puerto {puerto} no arrancó")


class Workers:
    """Levanta workers locales y los mata al salir."""

    def __init__(self, nodos: dict[str, list[str]]):
        self.nodos, self.procesos = nodos, []

    def __enter__(self):
        registros = TRABAJO / "registros"
        registros.mkdir(parents=True, exist_ok=True)
        for nombre, extra in self.nodos.items():
            log = open(registros / f"{nombre}.log", "a", encoding="utf-8")
            p = subprocess.Popen([PY, "-u", str(RAIZ / "motor" / "worker.py"), "--host", "127.0.0.1",
                                  "--puerto", str(PUERTOS[nombre]), "--nombre", nombre,
                                  "--datos", str(TRABAJO / "nodos" / nombre), *extra],
                                 stdout=log, stderr=subprocess.STDOUT)
            self.procesos.append((p, log))
        for nombre in self.nodos:
            esperar_puerto(PUERTOS[nombre])
        return self

    def __exit__(self, *exc):
        for p, log in self.procesos:
            p.kill()
            p.wait()
            log.close()


def coordinar(manifiesto: Path, nodos: list[str], salida: Path | None, *extra: str) -> tuple[int, str]:
    cmd = [PY, str(RAIZ / "motor" / "coordinator.py"), "--manifiesto", str(manifiesto),
           "--workers", *[f"{n}=127.0.0.1:{PUERTOS[n]}" for n in nodos],
           "--log", str(TRABAJO / "intentos.jsonl"), *extra]
    if salida:
        cmd += ["--salida", str(salida)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, (r.stdout + r.stderr).strip()


def distribuir(origen: Path, nodos: list[str], replicas: int) -> None:
    subprocess.run([PY, str(RAIZ / "herramientas" / "distribuir.py"), str(origen), "--workers", *nodos,
                    "--replicas", str(replicas), "--local", str(TRABAJO / "nodos")],
                   check=True, capture_output=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--esquema", default="region-anio")
    ap.add_argument("--csv", type=Path, default=RAIZ / "datos" / "crudos" / "urgencias_chile_2024_2026.csv")
    a = ap.parse_args()

    origen = RAIZ / "datos" / "particiones" / a.esquema
    manifiesto = origen / "manifiesto.json"
    if TRABAJO.exists():
        shutil.rmtree(P.ruta_larga(TRABAJO))
    TRABAJO.mkdir(parents=True)

    print(f"Referencia Pandas desde {a.csv.name} ...")
    df = pd.read_csv(a.csv, encoding="utf-8-sig")
    ref = (df[df["categoria"] == FILTRO["categoria"]].groupby(["region", "anio", "semana"], as_index=False)["cantidad"]
           .sum().sort_values(["region", "anio", "semana"]).reset_index(drop=True))
    total_ref = int(df["cantidad"].sum())

    def igual_a_pandas(ruta: Path) -> bool:
        r = pd.read_csv(ruta).sort_values(["region", "anio", "semana"]).reset_index(drop=True)
        return r.equals(ref.astype(r.dtypes.to_dict()))

    resultados = []

    def registrar(nombre: str, ok: bool, salida: str) -> None:
        resultados.append((nombre, ok))
        print(f"\n=== {nombre}: {'OK' if ok else 'FALLA'}\n{salida}")

    todos = ["nodo1", "nodo2", "nodo3"]
    distribuir(origen, todos, replicas=2)
    filtro = [f"{k}={v}" for k, v in FILTRO.items()]

    # 1-3: sin fallas
    with Workers({n: [] for n in todos}):
        cod, out = coordinar(manifiesto, todos, TRABAJO / "r1.csv", "--filtro", *filtro, "--etiqueta", "normal")
        registrar("1 normal (3 workers, réplica 2)", cod == 0 and igual_a_pandas(TRABAJO / "r1.csv"), out)
        cod, out = coordinar(manifiesto, todos, None, "--consulta", "total", "--etiqueta", "total")
        registrar(f"3 total sin filtro = {total_ref:,}", cod == 0 and f"suma {total_ref:,}" in out, out)
    r = subprocess.run([PY, str(RAIZ / "motor" / "coordinator.py"), "--manifiesto", str(manifiesto),
                        "--escenario", "local", "--datos", str(origen), "--filtro", *filtro,
                        "--salida", str(TRABAJO / "r2.csv")], capture_output=True, text=True, encoding="utf-8")
    registrar("2 local (secuencial, p = 1)", r.returncode == 0 and igual_a_pandas(TRABAJO / "r2.csv"), r.stdout.strip())

    # 4: worker caído a mitad de camino
    with Workers({"nodo1": [], "nodo2": ["--caer-en", "3"], "nodo3": []}):
        cod, out = coordinar(manifiesto, todos, TRABAJO / "r4.csv", "--filtro", *filtro, "--etiqueta", "caida")
        registrar("4 worker caído (nodo2 en su 3.a tarea)",
                  cod == 0 and "nodo2" in out and igual_a_pandas(TRABAJO / "r4.csv"), out)

    # 5: worker congelado más que el timeout
    with Workers({"nodo1": ["--congelar-en", "2", "--congelar-s", "6"], "nodo2": [], "nodo3": []}):
        cod, out = coordinar(manifiesto, todos, TRABAJO / "r5.csv", "--filtro", *filtro,
                             "--timeout", "2", "--etiqueta", "congelado")
        registrar("5 worker congelado (nodo1, 6 s con timeout de 2 s)",
                  cod == 0 and "timeout" in out and igual_a_pandas(TRABAJO / "r5.csv"), out)

    # 6: réplicas corruptas (mismo tamaño, un byte cambiado). Se dañan TODAS las de nodo3:
    # con planificación «pull» no se sabe qué réplica tomará cada tarea, y así nodo3
    # se encuentra con un archivo dañado en cualquier tarea que tome.
    distribuir(origen, todos, replicas=2)
    victimas = sorted((TRABAJO / "nodos" / "nodo3").glob("*.csv.gz"))
    for victima in victimas:
        b = bytearray(victima.read_bytes())
        b[len(b) // 2] ^= 0x01
        victima.write_bytes(b)
    with Workers({n: [] for n in todos}):
        cod, out = coordinar(manifiesto, todos, TRABAJO / "r6.csv", "--filtro", *filtro, "--etiqueta", "corrupta")
        registrar(f"6 particiones corruptas (las {len(victimas)} réplicas de nodo3)",
                  cod == 0 and "particion_invalida" in out and "workers caídos" not in out
                  and igual_a_pandas(TRABAJO / "r6.csv"), out)

    # 7: sin réplica no hay a quién reasignar -> INCOMPLETO, nunca una suma parcial
    distribuir(origen, todos, replicas=1)
    with Workers({"nodo1": [], "nodo2": ["--caer-en", "1"], "nodo3": []}):
        cod, out = coordinar(manifiesto, todos, TRABAJO / "r7.csv", "--filtro", *filtro, "--etiqueta", "sin_replica")
        registrar("7 sin réplica + caída -> INCOMPLETO", cod == 2 and "INCOMPLETO" in out
                  and not (TRABAJO / "r7.csv").exists(), out)

    print("\nResumen:")
    for nombre, ok in resultados:
        print(f"  {'OK   ' if ok else 'FALLA'} {nombre}")
    return 0 if all(ok for _, ok in resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
