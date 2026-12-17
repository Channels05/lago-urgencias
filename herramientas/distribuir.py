"""Reparte las particiones entre los workers con un factor de réplica (como HDFS).

    # pruebas en el anfitrión: una carpeta por worker
    python herramientas/distribuir.py datos/particiones/region-anio --workers nodo1 nodo2 nodo3 \\
        --replicas 2 --local pruebas/nodos

La partición i queda en los workers i, i+1, ..., i+r-1 (módulo n). Así cada
worker recibe más o menos la misma cantidad y, con r = 2, si cae un worker
todas sus particiones siguen en otro.

Escribe `asignacion.json` en la carpeta de destino (qué partición está en qué
worker). La copia a las VM por scp se agrega en la fase 2.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "motor"))
import particiones as P  # noqa: E402


def asignar(archivos: list[str], workers: list[str], replicas: int) -> dict[str, list[str]]:
    if not 1 <= replicas <= len(workers):
        raise ValueError(f"la réplica debe estar entre 1 y {len(workers)}")
    n = len(workers)
    return {a: [workers[(i + k) % n] for k in range(replicas)] for i, a in enumerate(archivos)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("particiones", type=Path, help="carpeta con manifiesto.json")
    ap.add_argument("--workers", nargs="+", required=True)
    ap.add_argument("--replicas", type=int, default=2)
    ap.add_argument("--local", type=Path, required=True, help="carpeta donde crear una subcarpeta por worker")
    a = ap.parse_args()

    origen = P.ruta_larga(a.particiones)
    m = P.verificar_todo(origen, profunda=False)
    plan = asignar([e["archivo"] for e in m["particiones"]], a.workers, a.replicas)

    destino = P.ruta_larga(a.local)
    for w in a.workers:
        carpeta = destino / w
        if carpeta.exists():
            shutil.rmtree(carpeta)
        carpeta.mkdir(parents=True)
    for archivo, ws in plan.items():
        for w in ws:
            shutil.copy2(origen / archivo, destino / w / archivo)
    (destino / "asignacion.json").write_text(json.dumps(
        {"origen": str(a.particiones), "esquema": m["esquema"], "replicas": a.replicas,
         "workers": a.workers, "asignacion": plan}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for w in a.workers:
        print(f"{w}: {sum(w in ws for ws in plan.values())} particiones")
    return 0


if __name__ == "__main__":
    sys.exit(main())
