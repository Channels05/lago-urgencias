
from __future__ import annotations

import argparse
import hashlib
import json
import os
import socket
import socketserver
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import consultas as C  # noqa: E402
import particiones as P  # noqa: E402

MAX_SOLICITUD = 64 * 1024
TIMEOUT_LECTURA = 10.0
TIMEOUT_DESCARGA = 60.0


def leer_linea(conexion: socket.socket) -> bytes | None:
    datos = b""
    while b"\n" not in datos:
        bloque = conexion.recv(4096)
        if not bloque:
            return datos or None
        datos += bloque
        if len(datos) > MAX_SOLICITUD:
            raise ValueError("solicitud demasiado larga")
    return datos.split(b"\n", 1)[0]


def validar_tarea(m: dict) -> None:
    for campo in ("tarea_id", "intento", "particion", "consulta", "filtro"):
        if campo not in m:
            raise ValueError(f"falta el campo {campo!r}")
    p = m["particion"]
    if not isinstance(p, dict) or not {"archivo", "sha256", "bytes", "filas", "suma_cantidad"} <= p.keys():
        raise ValueError("'particion' incompleta")
    nombre = p["archivo"]
    if not isinstance(nombre, str) or "/" in nombre or "\\" in nombre or nombre.startswith("."):
        raise ValueError("nombre de archivo inválido")   # nada de rutas fuera de la carpeta de datos
    if "url" in p and not (isinstance(p["url"], str) and p["url"].startswith(("http://", "https://"))):
        raise ValueError("'url' inválida")
    C.validar(m["consulta"], m["filtro"])


class Manejador(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        srv: Servidor = self.server  # type: ignore[assignment]
        self.request.settimeout(TIMEOUT_LECTURA)
        origen = f"{self.client_address[0]}:{self.client_address[1]}"
        try:
            linea = leer_linea(self.request)
            if linea is None:
                return  # prueba de conectividad
            m = json.loads(linea.decode("utf-8"))
            if not isinstance(m, dict):
                raise ValueError("la solicitud debe ser un objeto JSON")
            tipo = m.get("tipo")
            if tipo == "inventario":
                self.responder({"worker": srv.nombre, "estado": "ok", "particiones": srv.inventario(),
                                "lee_de_minio": srv.minio})
                return
            if tipo != "tarea":
                raise ValueError(f"tipo desconocido {tipo!r}")
            validar_tarea(m)
        except (ValueError, OSError) as e:
            srv.log(f"solicitud inválida desde {origen}: {e}")
            self.responder({"worker": srv.nombre, "estado": "solicitud_invalida", "error": str(e)})
            return
        self.responder(srv.procesar(m))

    def responder(self, r: dict) -> None:
        try:
            self.request.sendall(json.dumps(r, ensure_ascii=False).encode("utf-8") + b"\n")
        except OSError as e:
            self.server.log(f"no se pudo responder (¿el coordinador ya no espera?): {e}")  # type: ignore[attr-defined]


class Servidor(socketserver.TCPServer):
    allow_reuse_address = True

    def __init__(self, direccion, nombre: str, datos: Path, verificar: bool,
                 caer_en: int | None, congelar_en: int | None, congelar_s: float, minio: bool = False) -> None:
        super().__init__(direccion, Manejador)
        self.nombre, self.datos, self.verificar = nombre, P.ruta_larga(datos), verificar
        self.minio = minio
        self.caer_en, self.congelar_en, self.congelar_s = caer_en, congelar_en, congelar_s
        self.tareas = 0

    def log(self, texto: str) -> None:
        print(f"{time.strftime('%H:%M:%S')} [{self.nombre}] {texto}", flush=True)

    def inventario(self) -> list[str]:
        return [] if self.minio else sorted(p.name for p in self.datos.glob("*.csv.gz"))

    def descargar(self, entrada: dict) -> tuple[Path, float]:
        """Baja la partición desde MinIO a la caché verificando tamaño y SHA-256 al vuelo."""
        t0 = time.perf_counter()
        ruta = self.datos / entrada["archivo"]
        h, n = hashlib.sha256(), 0
        with urllib.request.urlopen(entrada["url"], timeout=TIMEOUT_DESCARGA) as r, open(ruta, "wb") as f:
            while bloque := r.read(1 << 16):
                h.update(bloque)
                n += len(bloque)
                f.write(bloque)
        if n != entrada["bytes"] or h.hexdigest() != entrada["sha256"]:
            ruta.unlink(missing_ok=True)
            raise P.ParticionInvalida(f"lo descargado no calza con el manifiesto ({n} bytes)")
        return ruta, time.perf_counter() - t0

    def procesar(self, m: dict) -> dict:
        self.tareas += 1
        entrada, tid = m["particion"], m["tarea_id"]
        base = {"worker": self.nombre, "tarea_id": tid, "intento": m["intento"]}
        if self.caer_en == self.tareas:
            self.log(f"SIMULACIÓN: el worker se cae en la tarea {tid}")
            os._exit(1)
        if self.congelar_en == self.tareas:
            self.log(f"SIMULACIÓN: congelado {self.congelar_s} s en la tarea {tid}")
            time.sleep(self.congelar_s)
            self.log(f"despierta y sigue con {tid} (nadie lo espera ya)")

        descarga = 0.0
        if self.minio:
            if "url" not in entrada:
                return base | {"estado": "particion_ausente", "error": "la tarea no trae URL de MinIO"}
            try:
                ruta, descarga = self.descargar(entrada)
            except P.ParticionInvalida as e:
                self.log(f"{tid}: {e}")
                return base | {"estado": "particion_invalida", "error": str(e)}
            except OSError as e:          # MinIO caído, URL vencida (403) o red: esta tarea no se puede hacer aquí
                self.log(f"{tid}: no se pudo descargar: {e}")
                return base | {"estado": "particion_ausente", "error": f"descarga fallida: {e}"}
            try:
                return self._procesar_archivo(ruta, entrada, m, base, descarga, verificar=False)
            finally:
                ruta.unlink(missing_ok=True)
        ruta = self.datos / entrada["archivo"]
        if not ruta.exists():
            return base | {"estado": "particion_ausente", "error": f"no tengo {entrada['archivo']}"}
        return self._procesar_archivo(ruta, entrada, m, base, descarga, verificar=self.verificar)

    def _procesar_archivo(self, ruta: Path, entrada: dict, m: dict, base: dict, descarga: float,
                          verificar: bool) -> dict:
        tid = m["tarea_id"]
        t0 = time.perf_counter()
        if verificar:
            try:
                P.verificar_particion(self.datos, entrada, profunda=False)
            except P.ParticionInvalida as e:
                self.log(f"{tid}: partición inválida: {e}")
                return base | {"estado": "particion_invalida", "error": str(e)}
        t1 = time.perf_counter()
        try:
            parcial, filas, suma = C.ejecutar(ruta, m["consulta"], m["filtro"])
        except (OSError, EOFError, ValueError, KeyError) as e:
            return base | {"estado": "particion_invalida", "error": f"no se pudo leer: {e}"}
        t2 = time.perf_counter()
        # La lectura completa también recuenta filas y suma: si no calzan, la partición está mal
        if (filas, suma) != (entrada["filas"], entrada["suma_cantidad"]):
            return base | {"estado": "particion_invalida",
                           "error": f"{filas} filas / suma {suma}; se esperaba {entrada['filas']} / {entrada['suma_cantidad']}"}
        self.log(f"{tid} {entrada['archivo']}: {filas} filas en {t2 - t0:.3f} s"
                 + (f" (+{descarga:.3f} s de descarga)" if self.minio else ""))
        return base | {"estado": "ok", "parcial": parcial, "filas_leidas": filas,
                       "suma_particion": suma, "segundos_verificacion": t1 - t0,
                       "segundos_proceso": t2 - t1, "segundos_descarga": descarga}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--puerto", type=int, default=9000)
    ap.add_argument("--nombre", default=socket.gethostname())
    ap.add_argument("--datos", type=Path, help="carpeta con las particiones .csv.gz (modo disco)")
    ap.add_argument("--origen", choices=["disco", "minio"], default="disco",
                    help="disco: particiones en --datos; minio: las descarga por tarea desde la URL que manda el coordinador")
    ap.add_argument("--cache", type=Path, default=Path.home() / "cache", help="carpeta temporal del modo minio")
    ap.add_argument("--sin-verificar", action="store_true", help="no revisar SHA-256 (solo para medir su costo)")
    ap.add_argument("--caer-en", type=int, help="simular caída en la N-ésima tarea")
    ap.add_argument("--congelar-en", type=int, help="simular congelamiento en la N-ésima tarea")
    ap.add_argument("--congelar-s", type=float, default=30.0)
    a = ap.parse_args()
    if a.origen == "minio":
        a.cache.mkdir(parents=True, exist_ok=True)
        a.datos = a.cache
    elif not a.datos or not a.datos.is_dir():
        sys.exit(f"no existe la carpeta de datos {a.datos}")

    with Servidor((a.host, a.puerto), a.nombre, a.datos, not a.sin_verificar,
                  a.caer_en, a.congelar_en, a.congelar_s, minio=a.origen == "minio") as srv:
        srv.log(f"escuchando en {a.host}:{a.puerto}; " + ("lee las particiones desde MinIO (caché en "
                f"{a.cache})" if srv.minio else f"{len(srv.inventario())} particiones en {a.datos}"))
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            srv.log("detenido")


if __name__ == "__main__":
    main()
