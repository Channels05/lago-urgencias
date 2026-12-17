"""Evidencia 1: las tres VM ejecutándose simultáneamente e identificadas.

Requiere el clúster encendido (iniciar_cluster.ps1). Uso:
    python cluster/capturar_evidencia.py

Para cada nodo pide al monitor de QEMU (127.0.0.1:4560-4562) un `screendump`
de su pantalla (muestra "nodoN login:") y lee del sistema el proceso QEMU
correspondiente (PID, hora de inicio, memoria). Lo combina en una imagen con
la fecha y hora de la captura: evidencias/D_tres_vm.png
"""
from __future__ import annotations

import socket
import time
from datetime import datetime
from pathlib import Path

import psutil
from PIL import Image, ImageDraw, ImageFont

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent                                           # proyecto-final/
SALIDA = RAIZ / "evidencias" / "D_tres_vm.png"
NODOS = [("nodo0", "coordinador", 4560), ("nodo1", "worker 1", 4561), ("nodo2", "worker 2", 4562)]


def screendump(puerto: int, destino: Path) -> None:
    destino.unlink(missing_ok=True)
    with socket.create_connection(("127.0.0.1", puerto), timeout=5) as s:
        time.sleep(0.3)
        s.recv(4096)                                         # saludo del monitor
        s.sendall(f"screendump {destino.as_posix()} -f png\n".encode())
        time.sleep(1.0)
    for _ in range(20):
        if destino.exists() and destino.stat().st_size > 0:
            return
        time.sleep(0.2)
    raise RuntimeError(f"QEMU no generó {destino}")


def proceso_qemu(nodo: str) -> psutil.Process:
    for p in psutil.process_iter(["name", "cmdline"]):
        cmd = p.info["cmdline"] or []
        if p.info["name"] and "qemu-system" in p.info["name"] and "-name" in cmd \
                and cmd[cmd.index("-name") + 1] == nodo:
            return p
    raise RuntimeError(f"no hay proceso QEMU para {nodo}")


def fuente(tam: int):
    for nombre in ("segoeui.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(nombre, tam)
        except OSError:
            pass
    return ImageFont.load_default()


def main() -> None:
    tmp = AQUI / "registros"
    capturas, datos = [], []
    momento = datetime.now()
    for nodo, rol, puerto in NODOS:
        img = tmp / f"pantalla_{nodo}.png"
        screendump(puerto, img)
        pantalla = Image.open(img).convert("RGB")
        # Recorta al área con texto (el resto de la consola es negro) y la amplía para que se lea
        x0, y0, x1, y1 = pantalla.getbbox() or (0, 0, pantalla.width, pantalla.height)
        recorte = pantalla.crop((0, max(y0 - 12, 0), min(max(x1 + 40, 520), pantalla.width),
                                 min(y1 + 12, pantalla.height)))
        capturas.append(recorte.resize((recorte.width * 2, recorte.height * 2), Image.NEAREST))
        p = proceso_qemu(nodo)
        datos.append((nodo, rol, p.pid, datetime.fromtimestamp(p.create_time()),
                      p.memory_info().rss / 2**20))

    ancho = max(c.width for c in capturas)
    alto = max(c.height for c in capturas)
    margen, cab, pie = 20, 70, 50
    fila = cab + alto + margen
    lienzo = Image.new("RGB", (ancho + 2 * margen, 3 * fila + pie + margen), "white")
    d = ImageDraw.Draw(lienzo)
    f_tit, f_txt = fuente(26), fuente(19)
    for i, (c, (nodo, rol, pid, inicio, mb)) in enumerate(zip(capturas, datos)):
        x, y = margen, margen + i * fila
        d.text((x, y), f"{nodo} — {rol}", fill="#0b0b0b", font=f_tit)
        d.text((x, y + 34), f"QEMU PID {pid} · iniciado {inicio:%d-%m-%Y %H:%M:%S} · {mb:.0f} MB en el anfitrión",
               fill="#52514e", font=f_txt)
        lienzo.paste(c, (x, y + cab))
        d.rectangle([x - 1, y + cab - 1, x + c.width, y + cab + c.height], outline="#888780")
    d.text((margen, 3 * fila + 10),
           f"Captura simultánea vía monitor de QEMU (screendump) — "
           f"{momento:%Y-%m-%d %H:%M:%S} — anfitrión Windows, QEMU 11.0.0, WHPX",
           fill="#52514e", font=f_txt)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    lienzo.save(SALIDA)
    for nodo, rol, pid, inicio, mb in datos:
        print(f"{nodo:6s} {rol:12s} PID {pid:6d}  inicio {inicio:%H:%M:%S}  {mb:6.0f} MB")
    print(f"Evidencia guardada en {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
