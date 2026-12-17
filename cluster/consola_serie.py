"""Controla la consola serie de una VM QEMU a través de un socket TCP.

QEMU se lanza con  -serial tcp:127.0.0.1:<puerto>,server=on,wait=off
y este módulo se conecta a ese puerto para leer la salida del invitado
y escribirle comandos, como si fuera un teclado conectado al puerto serie.
Todo lo que se recibe se guarda también en un archivo de registro.
"""
from __future__ import annotations

import re
import socket
import time
from pathlib import Path


class ConsolaSerie:
    def __init__(self, puerto: int, registro: Path, host: str = "127.0.0.1",
                 espera_conexion: float = 30.0) -> None:
        limite = time.monotonic() + espera_conexion
        while True:
            try:
                self.sock = socket.create_connection((host, puerto), timeout=2)
                break
            except OSError:
                if time.monotonic() > limite:
                    raise
                time.sleep(0.5)
        self.sock.settimeout(0.5)
        self.buffer = ""
        registro.parent.mkdir(parents=True, exist_ok=True)
        self.log = registro.open("a", encoding="utf-8", errors="replace")

    def _leer(self) -> None:
        try:
            datos = self.sock.recv(4096)
        except socket.timeout:
            return
        if not datos:
            raise ConnectionError("QEMU cerró la consola serie")
        texto = datos.decode("utf-8", errors="replace")
        self.buffer += texto
        self.log.write(texto)
        self.log.flush()

    def esperar(self, patron: str, timeout: float = 120.0) -> str:
        """Espera hasta que la salida contenga `patron` (regex); devuelve lo leído."""
        regex = re.compile(patron)
        limite = time.monotonic() + timeout
        while True:
            m = regex.search(self.buffer)
            if m:
                leido = self.buffer[: m.end()]
                self.buffer = self.buffer[m.end():]
                return leido
            if time.monotonic() > limite:
                cola = self.buffer[-500:]
                raise TimeoutError(f"No apareció {patron!r} en {timeout}s. Último texto:\n{cola}")
            self._leer()

    def enviar(self, texto: str) -> None:
        self.sock.sendall(texto.encode("utf-8"))

    def linea(self, texto: str) -> None:
        self.enviar(texto + "\n")

    def ejecutar(self, comando: str, prompt: str = r"[#$] $", timeout: float = 300.0) -> str:
        """Envía un comando y espera el prompt; además verifica el código de salida."""
        marca = f"__FIN_{int(time.monotonic() * 1000)}__"
        # El marcador va en una línea aparte para que funcione también tras un heredoc.
        self.linea(f"{comando}\necho {marca}$?")
        salida = self.esperar(re.escape(marca) + r"(\d+)", timeout)
        codigo = int(re.search(re.escape(marca) + r"(\d+)", salida).group(1))
        if codigo != 0:
            raise RuntimeError(f"Falló ({codigo}): {comando}\n{salida[-1500:]}")
        return salida

    def cerrar(self) -> None:
        try:
            self.sock.close()
        finally:
            self.log.close()
