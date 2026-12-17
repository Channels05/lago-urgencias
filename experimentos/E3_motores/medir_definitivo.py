"""E3 definitivo: clúster propio con 1 y 2 workers, 5 repeticiones intercaladas, y los otros motores.

    python experimentos/E3_motores/medir_definitivo.py            # clúster encendido y desplegado con los 8 años
    python experimentos/E3_motores/medir_definitivo.py --reps 1   # prueba

Los casos se intercalan y el orden se alterna (1-2, 2-1, 1-2...), para que un cambio de temperatura o de carga no
favorezca a uno solo. Se registra la CPU cada 5 s y, si el notebook se desenchufa, la serie se detiene.

Salida: resultados/E3_cluster_definitivo.jsonl, resultados/E3_cpu.csv y resultados/E3_condiciones.json. Después llama a
comparar_motores.py, que mide DuckDB, Pandas y Spark y arma resultados/E3_motores.csv y su resumen.
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
RES = RAIZ / "resultados"
SALIDA, CPU, COND = RES / "E3_cluster_definitivo.jsonl", RES / "E3_cpu.csv", RES / "E3_condiciones.json"

# Un solo proceso de PowerShell que escribe una línea cada 5 s (abrir uno por muestra cargaría la CPU).
MUESTRA = r"""
while ($true) {
  $c = Get-CimInstance Win32_PerfFormattedData_Counters_ProcessorInformation -Filter "Name='_Total'"
  $b = Get-CimInstance Win32_Battery
  $m = Get-CimInstance Win32_OperatingSystem
  $q = 0; Get-Process qemu* -ErrorAction SilentlyContinue | ForEach-Object { $q += $_.CPU }
  [Console]::Out.WriteLine(("{0},{1},{2},{3},{4},{5},{6}" -f (Get-Date -Format s), $c.PercentProcessorPerformance,
    $c.PercentProcessorTime, [int]$q, [int]($m.FreePhysicalMemory / 1024), $b.EstimatedChargeRemaining, ($b.BatteryStatus -ne 1)))
  Start-Sleep -Seconds 5
}
"""


class Muestreo:
    """Guarda cada muestra con el caso que se está midiendo en ese momento."""

    def __init__(self) -> None:
        self.caso, self.enchufado, self.ultima = "preparacion", None, None
        self.p = subprocess.Popen(["powershell", "-NoProfile", "-Command", MUESTRA], stdout=subprocess.PIPE, text=True,
                                  stdin=subprocess.DEVNULL)
        self.f = CPU.open("w", encoding="utf-8", newline="")
        self.w = csv.writer(self.f, lineterminator="\n")
        self.w.writerow(["fecha", "cpu_pct_nominal", "cpu_pct_uso", "qemu_cpu_s", "ram_libre_mb", "bateria_pct", "conectado", "caso"])
        threading.Thread(target=self._leer, daemon=True).start()

    def _leer(self) -> None:
        for linea in self.p.stdout:
            x = linea.strip().split(",")
            if len(x) != 7:
                continue
            self.ultima, self.enchufado = x, x[6] == "True"
            self.w.writerow([*x, self.caso])
            self.f.flush()

    def cerrar(self) -> None:
        self.p.kill()
        time.sleep(0.5)
        self.f.close()


def correr(p: int, rep: int) -> bool:
    r = subprocess.run([sys.executable, "-u", "cluster/ejecutar_cluster.py", "correr", "--origen", "minio", "--filtro",
                        "id_causa=2", "--workers-n", str(p), "--etiqueta", f"e3_p{p}_r{rep}", "--resumen-json", str(SALIDA)],
                       cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print(r.stdout[-1500:], r.stderr[-1500:], flush=True)
    return r.returncode == 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--sin-motores", action="store_true", help="solo el clúster")
    a = ap.parse_args()
    m = Muestreo()
    ok, inicio = True, datetime.now().isoformat(timespec="seconds")
    try:
        fin = time.monotonic() + 40
        while m.enchufado is None and time.monotonic() < fin:
            time.sleep(1)
        if not m.enchufado:
            raise SystemExit("el notebook no está enchufado: con batería la CPU baja y la medición no vale")
        SALIDA.unlink(missing_ok=True)
        time.sleep(20)                                    # línea base en reposo
        for rep in range(1, a.reps + 1):
            for p in ((1, 2) if rep % 2 else (2, 1)):
                m.caso = f"cluster_p{p}_r{rep}"
                t0 = time.perf_counter()
                ok = correr(p, rep)
                m.caso = "pausa"
                if not ok:
                    raise SystemExit(f"falló p={p}, repetición {rep}")
                x = json.loads(SALIDA.read_text(encoding="utf-8").splitlines()[-1])
                print(f"rep {rep} p={p}: {x['t_total']:.1f} s, idéntico: {x['igual_a_pandas']}, reintentos "
                      f"{x['reintentos']} ({time.perf_counter() - t0:.0f} s con la comparación)", flush=True)
                if not m.enchufado:
                    raise SystemExit("se desenchufó durante la serie: queda incompleta")
                time.sleep(10)
        if not a.sin_motores:
            m.caso = "motores"
            r = subprocess.run([sys.executable, "-u", "experimentos/E3_motores/comparar_motores.py", "--repeticiones",
                                str(a.reps)], cwd=RAIZ)
            ok = r.returncode == 0
    finally:
        m.cerrar()
        COND.write_text(json.dumps({"inicio": inicio, "fin": datetime.now().isoformat(timespec="seconds"),
                                    "repeticiones": a.reps, "completa": ok}, indent=1), encoding="utf-8", newline="\n")
    print("SERIE COMPLETA" if ok else "SERIE CON ERRORES", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
