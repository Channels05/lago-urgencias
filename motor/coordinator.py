
from __future__ import annotations

import argparse
import csv
import json
import socket
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import consultas as C  # noqa: E402
import particiones as P  # noqa: E402

MAX_RESPUESTA = 16 * 1024 * 1024


class ErrorWorker(Exception):
    """Falla del worker o de la red: el worker se da por caído."""


class RechazoParticion(Exception):
    """El worker está vivo pero no puede usar esa réplica."""


@dataclass
class Worker:
    nombre: str
    host: str
    puerto: int

    @classmethod
    def desde_texto(cls, texto: str) -> "Worker":
        nombre, direccion = texto.split("=", 1)
        host, puerto = direccion.rsplit(":", 1)
        return cls(nombre, host, int(puerto))


@dataclass
class Tarea:
    tarea_id: str
    entrada: dict
    intento: int = 0
    excluidos: set = field(default_factory=set)


def conversar(w: Worker, mensaje: dict, timeout: float) -> dict:
    try:
        with socket.create_connection((w.host, w.puerto), timeout=timeout) as c:
            c.settimeout(timeout)
            c.sendall(json.dumps(mensaje, ensure_ascii=False).encode("utf-8") + b"\n")
            datos = b""
            while b"\n" not in datos:
                bloque = c.recv(65536)
                if not bloque:
                    raise ErrorWorker("la conexión se cerró sin respuesta completa")
                datos += bloque
                if len(datos) > MAX_RESPUESTA:
                    raise ErrorWorker("respuesta demasiado larga")
    except socket.timeout:
        raise ErrorWorker(f"sin respuesta en {timeout} s (timeout)") from None
    except OSError as e:
        raise ErrorWorker(f"error de conexión: {e}") from None
    try:
        r = json.loads(datos.split(b"\n", 1)[0].decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise ErrorWorker("la respuesta no es JSON válido") from None
    if not isinstance(r, dict):
        raise ErrorWorker("la respuesta no es un objeto JSON")
    return r


def validar_respuesta(r: dict, w: Worker, t: Tarea) -> dict:
    if r.get("worker") != w.nombre:
        raise ErrorWorker(f"identidad inesperada {r.get('worker')!r}")
    estado = r.get("estado")
    if estado in ("particion_invalida", "particion_ausente"):
        raise RechazoParticion(f"{estado}: {r.get('error')}")
    if estado != "ok":
        raise ErrorWorker(f"estado {estado!r}: {r.get('error')}")
    if (r.get("tarea_id"), r.get("intento")) != (t.tarea_id, t.intento):
        raise ErrorWorker(f"responde a {r.get('tarea_id')}#{r.get('intento')}, se pidió {t.tarea_id}#{t.intento}")
    e = t.entrada
    if (r.get("filas_leidas"), r.get("suma_particion")) != (e["filas"], e["suma_cantidad"]):
        raise ErrorWorker("filas o suma de la partición no calzan con el manifiesto")
    parcial = r.get("parcial")
    if not isinstance(parcial, list) or not all(
            isinstance(f, list) and f and isinstance(f[-1], int) and not isinstance(f[-1], bool) and f[-1] >= 0
            for f in parcial):
        raise ErrorWorker("'parcial' mal formado")
    return r


class Planificador:
    def __init__(self, tareas: list[Tarea], replicas: dict[str, set[str]], workers: list[str]):
        self.pendientes = list(tareas)
        self.replicas = replicas
        self.vivos = set(workers)
        self.en_curso = 0
        self.resultados: dict[str, dict] = {}
        self.descartadas = 0
        self.cv = threading.Condition()

    def tomar(self, nombre: str) -> Tarea | None:
        with self.cv:
            while nombre in self.vivos:
                for i, t in enumerate(self.pendientes):
                    if nombre in self.replicas.get(t.entrada["archivo"], ()) and nombre not in t.excluidos:
                        self.pendientes.pop(i)
                        t.intento += 1
                        self.en_curso += 1
                        return t
                if self.en_curso == 0:
                    return None         # no queda nada que este worker pueda hacer
                self.cv.wait(0.2)       # otra tarea en curso podría volver a la cola
            return None

    def completar(self, t: Tarea, r: dict) -> None:
        with self.cv:
            self.en_curso -= 1
            if t.tarea_id in self.resultados:
                self.descartadas += 1   # respuesta repetida: se ignora
            else:
                self.resultados[t.tarea_id] = r
            self.cv.notify_all()

    def devolver(self, t: Tarea, nombre: str, worker_caido: bool) -> None:
        with self.cv:
            self.en_curso -= 1
            t.excluidos.add(nombre)
            if worker_caido:
                self.vivos.discard(nombre)
            self.pendientes.insert(0, t)   # se reintenta primero
            self.cv.notify_all()


def ejecutar_distribuido(m: dict, workers: list[Worker], consulta: str, filtro: dict,
                         timeout: float, log: list) -> dict:
    t0 = time.perf_counter()
    # 1. Inventario: qué réplicas tiene cada worker
    replicas: dict[str, set[str]] = {}
    sin_inventario = []
    for w in workers:
        try:
            r = conversar(w, {"tipo": "inventario"}, timeout)
            # Un worker que lee de MinIO puede tomar cualquier partición que traiga URL: la réplica la da el almacenamiento.
            archivos = [e["archivo"] for e in m["particiones"] if "url" in e] if r.get("lee_de_minio") \
                else r.get("particiones", [])
            for archivo in archivos:
                replicas.setdefault(archivo, set()).add(w.nombre)
        except ErrorWorker as e:
            sin_inventario.append(f"{w.nombre}: {e}")
    vivos = [w for w in workers if not any(s.startswith(w.nombre + ":") for s in sin_inventario)]

    # 2. Tareas: una por partición del manifiesto
    tareas = [Tarea(f"t-{i:04d}", e) for i, e in enumerate(m["particiones"])]
    plan = Planificador(tareas, replicas, [w.nombre for w in vivos])
    candado_log = threading.Lock()

    def hilo(w: Worker) -> None:
        while (t := plan.tomar(w.nombre)) is not None:
            msg = {"tipo": "tarea", "tarea_id": t.tarea_id, "intento": t.intento,
                   "particion": {k: t.entrada[k] for k in ("archivo", "sha256", "bytes", "filas", "suma_cantidad", "url")
                                 if k in t.entrada},
                   "consulta": consulta, "filtro": filtro}
            ti = time.perf_counter()
            fila = {"tarea_id": t.tarea_id, "archivo": t.entrada["archivo"], "worker": w.nombre,
                    "intento": t.intento, "inicio": round(ti - t0, 6)}
            try:
                r = validar_respuesta(conversar(w, msg, timeout), w, t)
                fila |= {"estado": "ok", "segundos_verificacion": r["segundos_verificacion"],
                         "segundos_proceso": r["segundos_proceso"], "segundos_descarga": r.get("segundos_descarga", 0)}
                plan.completar(t, r)
            except RechazoParticion as e:
                fila |= {"estado": "rechazo", "detalle": str(e)}
                plan.devolver(t, w.nombre, worker_caido=False)
            except ErrorWorker as e:
                fila |= {"estado": "worker_caido", "detalle": str(e)}
                plan.devolver(t, w.nombre, worker_caido=True)
            fila["segundos_total"] = round(time.perf_counter() - ti, 6)
            with candado_log:
                log.append(fila)

    hilos = [threading.Thread(target=hilo, args=(w,), daemon=True) for w in vivos]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()

    # 3. Reduce y validación
    faltan = [t.tarea_id for t in tareas if t.tarea_id not in plan.resultados]
    t_total = time.perf_counter() - t0
    resumen = {"p": len(vivos), "tareas": len(tareas), "reintentos": sum(1 for f in log if f["estado"] != "ok"),
               "descartadas": plan.descartadas, "sin_inventario": sin_inventario,
               "workers_caidos": sorted({w.nombre for w in vivos} - plan.vivos), "t_total": t_total}
    if faltan:
        return resumen | {"estado": "INCOMPLETO", "faltan": faltan, "resultado": None}
    resultado = C.reducir([plan.resultados[t.tarea_id]["parcial"] for t in tareas])
    return resumen | {"estado": "completo", "resultado": resultado}


def ejecutar_local(m: dict, datos: Path, consulta: str, filtro: dict) -> dict:
    """Referencia secuencial (p = 1): mismas consultas, mismas verificaciones, sin red."""
    t0 = time.perf_counter()
    datos = P.ruta_larga(datos)
    parciales = []
    for e in m["particiones"]:
        P.verificar_particion(datos, e, profunda=False)
        parcial, filas, suma = C.ejecutar(datos / e["archivo"], consulta, filtro)
        if (filas, suma) != (e["filas"], e["suma_cantidad"]):
            raise P.ParticionInvalida(f"{e['archivo']}: no calza con el manifiesto")
        parciales.append(parcial)
    return {"estado": "completo", "p": 1, "tareas": len(parciales), "reintentos": 0, "descartadas": 0,
            "workers_caidos": [], "resultado": C.reducir(parciales), "t_total": time.perf_counter() - t0}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifiesto", type=Path, required=True)
    ap.add_argument("--escenario", choices=["distribuido", "local"], default="distribuido")
    ap.add_argument("--workers", nargs="+", default=["nodo1=10.0.2.2:9001", "nodo2=10.0.2.2:9002"])
    ap.add_argument("--datos", type=Path, help="carpeta de particiones (solo escenario local)")
    ap.add_argument("--consulta", choices=C.CONSULTAS, default="serie_semanal")
    ap.add_argument("--filtro", nargs="*", default=[], metavar="COLUMNA=VALOR")
    ap.add_argument("--timeout", type=float, default=5.0, help="segundos de espera por tarea antes de reasignar")
    ap.add_argument("--salida", type=Path, help="CSV con el resultado")
    ap.add_argument("--log", type=Path, help="JSONL con cada intento (para el experimento E4)")
    ap.add_argument("--etiqueta", default="", help="texto libre que se guarda en el log")
    a = ap.parse_args()

    m = P.cargar_manifiesto(P.ruta_larga(a.manifiesto.parent)) if a.manifiesto.name == "manifiesto.json" \
        else json.loads(a.manifiesto.read_text(encoding="utf-8"))
    filtro = dict(f.split("=", 1) for f in a.filtro)
    C.validar(a.consulta, filtro)

    intentos: list[dict] = []
    if a.escenario == "local":
        if not a.datos:
            ap.error("--escenario local necesita --datos")
        r = ejecutar_local(m, a.datos, a.consulta, filtro)
    else:
        r = ejecutar_distribuido(m, [Worker.desde_texto(t) for t in a.workers], a.consulta, filtro,
                                 a.timeout, intentos)

    print(f"[{a.escenario} | {a.consulta} {filtro or ''} | {r['tareas']} tareas | p = {r['p']}]")
    for s in r.get("sin_inventario", []):
        print(f"  sin inventario: {s}")
    for f in intentos:
        if f["estado"] != "ok":
            print(f"  {f['tarea_id']} {f['archivo']} en {f['worker']} (intento {f['intento']}): "
                  f"{f['estado']} -> {f['detalle']}")
    if r["workers_caidos"]:
        print(f"  workers caídos: {', '.join(r['workers_caidos'])}")
    if r["estado"] != "completo":
        print(f"  RESULTADO INCOMPLETO: faltan {len(r['faltan'])} tareas ({', '.join(r['faltan'][:5])}...). "
              f"No se informa una suma parcial. t_total {r['t_total']:.3f} s")
    else:
        total = sum(r["resultado"].values())
        print(f"  COMPLETO: {len(r['resultado'])} filas de resultado, suma {total:,} | "
              f"reintentos {r['reintentos']} | t_total {r['t_total']:.3f} s")
        if a.consulta == "total" and not filtro and total != m["total_cantidad"]:
            print(f"  ERROR: el manifiesto dice {m['total_cantidad']:,}")
            r["estado"] = "INCORRECTO"
        if a.salida:
            with a.salida.open("w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["region", "anio", "semana", "cantidad"] if a.consulta == "serie_semanal" else ["clave", "cantidad"])
                w.writerows(list(k) + [v] for k, v in r["resultado"].items())

    if a.log:
        with a.log.open("a", encoding="utf-8") as f:
            cabecera = {"fecha": datetime.now().isoformat(timespec="seconds"), "etiqueta": a.etiqueta,
                        "escenario": a.escenario, "consulta": a.consulta, "filtro": filtro,
                        "esquema": m.get("esquema"), "timeout": a.timeout}
            f.write(json.dumps(cabecera | {k: v for k, v in r.items() if k != "resultado"}
                               | {"intentos": intentos}, ensure_ascii=False) + "\n")
    return {"completo": 0, "INCOMPLETO": 2}.get(r["estado"], 3)


if __name__ == "__main__":
    sys.exit(main())
