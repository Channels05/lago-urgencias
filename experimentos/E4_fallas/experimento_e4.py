"""E4 — Tolerancia a fallas con reasignación de tareas, en el clúster QEMU real.

    python experimentos/E4_fallas/experimento_e4.py        (con el clúster encendido)

Pregunta: cuando falla un worker, ¿el resultado sigue siendo correcto? ¿cuánto tiempo extra cuesta?
Viene de la Guía 2, donde un worker caído o congelado dejaba el resultado INCOMPLETO.

Esquema region-anio (49 tareas), dos workers con réplica 2, consulta serie_semanal
(categoria = Respiratoria). Casos, alternados en cada repetición:
  sin_falla            referencia
  detenido             pkill -9 del worker de nodo2 a 1,5 s del inicio
  congelado            VM nodo2 congelada (monitor QEMU: stop) a 1,5 s; timeout 5 s
  congelado_t2         igual, con timeout 2 s (cuánto pesa el timeout en el tiempo total)
  corrupta             disco dañado en nodo2 (un byte cambiado en cada réplica)

Salida: resultados/E4_fallas.jsonl y evidencias/E4_<fecha>.log
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PY = sys.executable
CLUSTER = RAIZ / "cluster" / "ejecutar_cluster.py"
CASOS = {
    "sin_falla": ["correr", "--filtro", "categoria=Respiratoria", "--etiqueta", "e4_sin_falla"],
    "detenido": ["falla", "--tipo", "detenido", "--retraso", "1.5"],
    "congelado": ["falla", "--tipo", "congelado", "--retraso", "1.5", "--timeout", "5"],
    "congelado_t2": ["falla", "--tipo", "congelado", "--retraso", "1.5", "--timeout", "2"],
    "corrupta": ["falla", "--tipo", "corrupta"],
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repeticiones", type=int, default=5)
    a = ap.parse_args()

    ruta_log = RAIZ / "evidencias" / f"E4_{datetime.now():%Y%m%d_%H%M}.log"
    flog = ruta_log.open("w", encoding="utf-8")

    def log(t: str) -> None:
        print(t, flush=True)
        flog.write(t + "\n")
        flog.flush()

    salida = RAIZ / "resultados" / "E4_fallas.jsonl"
    salida.unlink(missing_ok=True)
    log(f"E4 fallas | {a.repeticiones} repeticiones | {datetime.now():%Y-%m-%d %H:%M}")
    r = subprocess.run([PY, str(CLUSTER), "desplegar", "--esquema", "region-anio"], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", cwd=RAIZ, timeout=900)
    if r.returncode:
        raise SystemExit(r.stdout + r.stderr)
    for rep in range(1, a.repeticiones + 1):
        for caso, args in CASOS.items():
            r = subprocess.run([PY, str(CLUSTER), *args, "--resumen-json", str(salida)], capture_output=True,
                               text=True, encoding="utf-8", errors="replace", cwd=RAIZ, timeout=900)
            lineas = salida.read_text(encoding="utf-8").splitlines()
            d = json.loads(lineas[-1]) | {"caso": caso, "rep": rep}
            lineas[-1] = json.dumps(d, ensure_ascii=False)
            salida.write_text("\n".join(lineas) + "\n", encoding="utf-8")
            log(f"  rep {rep} {caso:13s} {d['estado']:10s} t_total {d['t_total']:6.2f} s | reintentos "
                f"{d['reintentos']:2d} | {'idéntico' if d['igual_a_pandas'] else 'DISTINTO'} | código {r.returncode}")
    log(f"Resultados: {salida.relative_to(RAIZ)} | evidencia: {ruta_log.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
