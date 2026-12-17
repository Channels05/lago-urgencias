"""Registra el entorno experimental (hardware, SO, Python, librerías, QEMU).

Uso:  py -3.14 herramientas/registrar_entorno.py
Salida: resultados/entorno.json (y un resumen por pantalla).

Se ejecuta una vez antes de medir y de nuevo si cambia algo del equipo
(por ejemplo, si se actualiza una librería o se cambia el plan de energía).
"""
from __future__ import annotations

import datetime as dt
import importlib.metadata as md
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "resultados" / "entorno.json"

LIBRERIAS = [
    "numpy", "pandas", "matplotlib", "seaborn", "psutil",
    "dask", "distributed", "pyarrow", "pyspark",
]
QEMU_DIRS = [r"C:\Program Files\qemu"]


def comando(args: list[str], encoding: str = "utf-8") -> str | None:
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=30,
                           encoding=encoding, errors="replace")
        return (r.stdout or r.stderr).strip() or None
    except (OSError, subprocess.TimeoutExpired):
        return None


def powershell(expr: str) -> str | None:
    utf8 = "[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
    return comando(["powershell", "-NoProfile", "-Command", utf8 + expr])


def version(lib: str) -> str | None:
    try:
        return md.version(lib)
    except md.PackageNotFoundError:
        return None


def buscar_qemu() -> str | None:
    exe = shutil.which("qemu-system-x86_64")
    if exe:
        return exe
    for d in QEMU_DIRS:
        p = Path(d) / "qemu-system-x86_64.exe"
        if p.exists():
            return str(p)
    return None


def main() -> None:
    import psutil  # se importa aquí para que el error sea claro si falta

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    info: dict = {
        "fecha_registro": dt.datetime.now().isoformat(timespec="seconds"),
        "sistema_operativo": platform.platform(),
        "cpu": {
            "modelo": powershell("(Get-CimInstance Win32_Processor).Name")
            if os.name == "nt" else platform.processor(),
            "nucleos_fisicos": psutil.cpu_count(logical=False),
            "nucleos_logicos": psutil.cpu_count(logical=True),
            "frecuencia_mhz": getattr(psutil.cpu_freq(), "max", None),
        },
        "ram_gb": round(psutil.virtual_memory().total / 2**30, 2),
        "almacenamiento": {
            "unidad": str(RAIZ.anchor),
            "total_gb": round(psutil.disk_usage(str(RAIZ.anchor)).total / 2**30, 1),
            "libre_gb": round(psutil.disk_usage(str(RAIZ.anchor)).free / 2**30, 1),
            "tipo": powershell(
                "Get-PhysicalDisk | ForEach-Object { $_.FriendlyName + ' (' + $_.MediaType + ')' }"
            ) if os.name == "nt" else None,
        },
        "gpu": powershell(
            "(Get-CimInstance Win32_VideoController | ForEach-Object Name) -join '; '"
        ) if os.name == "nt" else None,
        "plan_energia": comando(["powercfg", "/getactivescheme"])
        if os.name == "nt" else None,
        "python": {"version": sys.version, "ejecutable": sys.executable},
        "librerias": {lib: version(lib) for lib in LIBRERIAS},
    }

    qemu = buscar_qemu()
    info["qemu"] = {
        "ejecutable": qemu,
        "version": comando([qemu, "--version"]).splitlines()[0] if qemu else None,
        "aceleradores": comando([qemu, "-accel", "help"]) if qemu else None,
    }

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(info, indent=2, ensure_ascii=False))
    print(f"\nGuardado en {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
