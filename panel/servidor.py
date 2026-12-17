"""Panel web del lago de urgencias: estado, datos, asistente con IA local, clúster y comparación de motores.

    docker compose up -d minio ollama
    python panel/servidor.py                 # abre http://127.0.0.1:8050

Solo escucha en 127.0.0.1. Los botones del clúster corren comandos fijos de la lista COMANDOS: desde la página no se
puede escribir un comando. Las consultas de la pestaña Datos van a DuckDB con parámetros validados (sin SQL libre),
y el asistente usa el mismo menú cerrado de ia/asistente.py.
"""
from __future__ import annotations

import csv
import json
import os
import socket
import statistics as st
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "ia"))
sys.path.insert(0, str(RAIZ / "herramientas"))
import asistente as AS  # noqa: E402
import consultas_lago as CL  # noqa: E402
import lago as LG  # noqa: E402

PUERTO = 8050
DESPLEGADO = RAIZ / "datos" / "particiones" / "manifiesto_minio_desplegado.json"
VMS = {"nodo0": 2220, "nodo1": 2221, "nodo2": 2222}            # SSH reenviado por QEMU: abierto = VM encendida
ZONAS = {
    "crudo/deis/": "ZIP originales del DEIS, tal como se publican, con SHA256SUMS",
    "urgencias/csv-gz/region-anio/": "Una partición por región y año (la leen los workers del clúster)",
    "urgencias/parquet/region-anio/": "Lo mismo en columnas, comprimido con zstd (lo leen DuckDB, Spark y la IA)",
}

@asynccontextmanager
async def ciclo(_app):
    threading.Thread(target=cargar_lago, daemon=True).start()
    calentar_ia()
    yield


app = FastAPI(title="Panel del lago de urgencias", lifespan=ciclo)
ESTADO: dict = {"lago": None, "asistente": None, "error_lago": None, "cargando": False, "ia_calentando": False}
CANDADO_IA = threading.Lock()


# ---------- lago en memoria (DuckDB sobre el Parquet de MinIO) ----------
def cargar_lago() -> None:
    ESTADO.update(cargando=True, error_lago=None)
    try:
        lg = CL.Lago("minio")
        ESTADO.update(lago=lg, asistente=AS.Asistente(lago=lg))
    except Exception as e:                       # MinIO apagado, sin .env, etc.
        ESTADO["error_lago"] = f"{type(e).__name__}: {e}"
    finally:
        ESTADO["cargando"] = False


def calentar_ia() -> None:
    """Carga el modelo y sus instrucciones en segundo plano, para que la primera pregunta no tarde ~95 s más."""
    if ESTADO["ia_calentando"]:
        return
    ESTADO["ia_calentando"] = True

    def tarea():
        try:
            AS.precalentar()
        finally:
            ESTADO["ia_calentando"] = False
    threading.Thread(target=tarea, daemon=True).start()


def lago() -> CL.Lago:
    if ESTADO["lago"] is None:
        raise HTTPException(503, ESTADO["error_lago"] or "El lago se está cargando; espera unos segundos.")
    return ESTADO["lago"]


@app.post("/api/lago/cargar")
def recargar() -> dict:
    if not ESTADO["cargando"]:
        threading.Thread(target=cargar_lago, daemon=True).start()
    return {"ok": True}


# ---------- estado general ----------
def puerto_abierto(p: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", p), timeout=0.3):
            return True
    except OSError:
        return False


def http_json(url: str, timeout: float = 1.0):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read() or b"{}") if r.status == 200 else None


@app.get("/api/estado")
def estado() -> dict:
    try:
        urllib.request.urlopen(LG.ENDPOINT + "/minio/health/live", timeout=1.0)
        minio = True
    except Exception:
        minio = False
    try:
        cargados = [m["name"] for m in http_json(AS.OLLAMA + "/api/ps")["models"]]
        ollama = {"activo": True, "modelo": AS.MODELO, "en_memoria": AS.MODELO in cargados,
                  "calentando": ESTADO["ia_calentando"]}
        if not ollama["en_memoria"]:
            calentar_ia()                          # Ollama se reinició o descargó el modelo: volver a prepararlo
    except Exception:
        ollama = {"activo": False, "modelo": AS.MODELO, "en_memoria": False, "calentando": False}
    despliegue = None
    if DESPLEGADO.exists():
        m = json.loads(DESPLEGADO.read_text(encoding="utf-8"))
        o = m.get("origen_datos", {})
        generado = time.mktime(time.strptime(o["generado"], "%Y-%m-%dT%H:%M:%S")) if "generado" in o else None
        anios = sorted({e["clave"]["anio"] for e in m["particiones"]})
        despliegue = {"particiones": len(m["particiones"]), "filas": m["total_filas"], "anios": anios,
                      "horas_restantes": None if generado is None
                      else round(o.get("vence_en_horas", 24) - (time.time() - generado) / 3600, 1)}
    if minio and ESTADO["lago"] is None and ESTADO["error_lago"] and not ESTADO["cargando"]:
        recargar()                                 # MinIO volvió: reintentar la carga del lago
    lg = ESTADO["lago"]
    return {"minio": minio, "ollama": ollama,
            "vms": {n: puerto_abierto(p) for n, p in VMS.items()},
            "despliegue": despliegue,
            "lago": {"cargado": lg is not None, "cargando": ESTADO["cargando"], "error": ESTADO["error_lago"],
                     "segundos_carga": None if lg is None else round(lg.segundos_carga, 1)},
            "tarea": {"accion": TAREA["accion"], "activa": TAREA["activa"]}}


@app.get("/api/lago/zonas")
def zonas() -> dict:
    try:
        s3, z = LG.cliente(), {}
        for pag in s3.get_paginator("list_objects_v2").paginate(Bucket=LG.BUCKET):
            for o in pag.get("Contents", []):
                k = o["Key"].rsplit("/", 1)[0] + "/"
                n, b = z.get(k, (0, 0))
                z[k] = (n + 1, b + o["Size"])
    except Exception as e:
        raise HTTPException(503, f"No se pudo leer MinIO: {e}")
    m = json.loads((RAIZ / "datos" / "particiones" / "urgencias-region-anio" / "manifiesto.json").read_text(encoding="utf-8"))
    return {"bucket": LG.BUCKET, "filas": m["total_filas"], "particiones": len(m["particiones"]),
            "anios": list(CL.ANIOS), "regiones": len(CL.REGIONES), "objetos": sum(n for n, _ in z.values()),
            "zonas": [{"zona": k, "descripcion": ZONAS.get(k, ""), "objetos": n, "mb": round(b / 1e6, 1)}
                      for k, (n, b) in sorted(z.items())]}


# ---------- datos ----------
@app.get("/api/opciones")
def opciones() -> dict:
    return {"anios": list(CL.ANIOS), "regiones": list(CL.REGIONES.values()),
            "indicadores": [{"id": k, "codigo": c, "descripcion": d} for k, (c, d) in CL.INDICADORES.items()]}


@app.get("/api/serie")
def serie(indicador: str = "atenciones_respiratorias", region: str = "", desde: int = 2018, hasta: int = 2025) -> dict:
    lg = lago()
    try:
        _, causa = CL.Lago._indicador({"indicador": indicador})
        d, h = CL.Lago._anios({"anio_desde": desde, "anio_hasta": hasta})
        cod = CL.codigo_region(region or None)
    except CL.ErrorConsulta as e:
        raise HTTPException(400, str(e))
    t0 = time.perf_counter()
    cur = lg.db.cursor()                          # un cursor por pedido: DuckDB no comparte conexiones entre hilos
    filtro_region = "" if cod is None else f" AND codigo_region = {cod}"
    donde = f"id_causa = {causa} AND anio BETWEEN {d} AND {h}"
    # Semana epidemiológica DEIS (domingo a sábado): su domingo cae en la semana-lunes anterior. Se agrupa por
    # (anio, semana), se ubica en el eje con el lunes que concentra la mayor parte y, si dos etiquetas caen en el mismo
    # lunes (p. ej. los primeros días de 2021 rotulados «semana 53 de 2021»), se suman bajo la etiqueta mayor.
    semanas = cur.execute(f"""
        WITH t AS (SELECT anio, semana, lunes, sum(cantidad) c FROM base WHERE {donde}{filtro_region} GROUP BY ALL),
             w AS (SELECT arg_max(lunes, c) pos, anio, semana, sum(c) tot FROM t GROUP BY anio, semana)
        SELECT pos, arg_max(anio, tot), arg_max(semana, tot), sum(tot) FROM w GROUP BY pos ORDER BY pos""").fetchall()
    ranking = cur.execute(f"SELECT codigo_region, sum(cantidad) FROM base WHERE {donde} GROUP BY 1 ORDER BY 2 DESC"
                          ).fetchall()
    por_anio = cur.execute(f"SELECT anio, sum(cantidad) FROM base WHERE {donde}{filtro_region} GROUP BY 1 ORDER BY 1"
                           ).fetchall()
    ms = (time.perf_counter() - t0) * 1000
    cur.close()
    valores = [int(x[3]) for x in semanas]
    pico = max(semanas, key=lambda x: x[3]) if semanas else None
    return {"indicador": indicador, "descripcion": CL.INDICADORES[indicador][1], "region": region or "Todo el país",
            "desde": d, "hasta": h, "ms": round(ms, 1),
            "semanas": [{"lunes": x[0].isoformat(), "anio": x[1], "semana": x[2], "cantidad": int(x[3])} for x in semanas],
            "por_anio": [{"anio": a, "cantidad": int(c)} for a, c in por_anio],
            "ranking": [{"region": CL.REGIONES[c], "cantidad": int(v)} for c, v in ranking],
            "kpi": {"total": sum(valores), "semanas": len(valores),
                    "promedio_semanal": round(sum(valores) / len(valores)) if valores else 0,
                    "pico": None if pico is None else {"lunes": pico[0].isoformat(), "anio": pico[1],
                                                       "semana": pico[2], "cantidad": int(pico[3])}}}


# ---------- asistente con IA local ----------
class Pregunta(BaseModel):
    pregunta: str = Field(min_length=3, max_length=300)


@app.post("/api/ia")
def preguntar(q: Pregunta) -> dict:
    lago()
    if not CANDADO_IA.acquire(blocking=False):
        raise HTTPException(409, "La IA está respondiendo otra pregunta; espera a que termine.")
    try:
        reg = ESTADO["asistente"].responder(q.pregunta.strip())
    except Exception as e:                         # Ollama apagado o sin el modelo
        raise HTTPException(503, f"No se pudo consultar a la IA ({type(e).__name__}: {e}). "
                                 "¿Está encendido Ollama? docker compose up -d ollama")
    finally:
        CANDADO_IA.release()
    return {k: reg.get(k) for k in ("pregunta", "respuesta", "verificacion", "resultado", "tiempos_s", "modelo",
                                    "texto_modelo", "numeros_no_encontrados", "llamadas", "corregida")} | {
        "interpretacion": reg.get("interpretacion_corregida") or reg.get("interpretacion"),
        "reintento": "interpretacion_corregida" in reg}


# ---------- experimentos ----------
@app.get("/api/experimentos")
def experimentos() -> dict:
    e3 = []
    ruta = RAIZ / "resultados" / "E3_motores.csv"
    if ruta.exists():
        grupos: dict[str, list] = {}
        for f in csv.DictReader(ruta.open(encoding="utf-8")):
            grupos.setdefault(f["motor"], []).append((float(f["segundos"]), f["identico"] == "True"))
        e3 = sorted(({"motor": m, "n": len(v), "mediana": st.median(s for s, _ in v),
                      "identico": all(i for _, i in v)} for m, v in grupos.items()), key=lambda x: x["mediana"])
    e5 = []
    ruta = RAIZ / "resultados" / "ia" / "E5_qwen3_4b_agente_resumen.md"
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8").split("| Métrica | Valor |", 1)[-1].splitlines()[2:]:
            if not linea.startswith("|"):
                break
            partes = [p.strip() for p in linea.strip("|").split("|")]
            e5.append({"metrica": partes[0], "valor": partes[1]})
    # Preguntas que no se usaron para ajustar las instrucciones: la medida honesta.
    for modo in ("agente", "menu"):
        ruta = RAIZ / "resultados" / "ia" / f"E5_qwen3_4b_{modo}_nuevas_resumen.md"
        if ruta.exists():
            fila = next((l for l in ruta.read_text(encoding="utf-8").splitlines() if l.startswith("| Resultado correcto")), None)
            if fila:
                e5.append({"metrica": f"Preguntas nuevas, no usadas para ajustar (modo {modo})",
                           "valor": fila.strip("|").split("|")[1].strip()})
    return {"e3": e3, "e5": e5}


# ---------- tareas del clúster (comandos fijos, una a la vez) ----------
PY = [sys.executable, "-u"]
def PS(script: str, *args: str) -> list[str]:
    """PowerShell con salida en UTF-8 (si no, las tildes llegan en la página de códigos de Windows)."""
    return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
            f"[Console]::OutputEncoding = [Text.Encoding]::UTF8; & '{script}' {' '.join(args)}"]
COMANDOS = {
    "preparar": [PS("cluster/iniciar_cluster.ps1", "-SinVentana"),
                 PY + ["herramientas/lago.py", "urls", "--host", "10.0.2.2:9100"],
                 PY + ["cluster/ejecutar_cluster.py", "desplegar", "--origen", "minio", "--anio", "2025"]],
    "correr": [PY + ["cluster/ejecutar_cluster.py", "correr", "--origen", "minio", "--filtro", "id_causa=2",
                     "--etiqueta", "panel"]],
    "falla": [PY + ["cluster/ejecutar_cluster.py", "falla", "--origen", "minio", "--tipo", "detenido",
                    "--retraso", "8"]],
    "duckdb": [PY + ["herramientas/consulta_duckdb.py", "--anio", "2025"], PY + ["herramientas/consulta_duckdb.py"]],
    "verificar": [PY + ["herramientas/lago.py", "verificar"]],
    "detener": [PS("cluster/detener_cluster.ps1")],
}
TAREA: dict = {"id": 0, "accion": None, "activa": False, "lineas": [], "codigo": None, "inicio": None, "fin": None}
CANDADO_TAREA = threading.Lock()


def mostrar_comando(cmd: list[str]) -> str:
    if cmd[0] == sys.executable:
        return "python " + " ".join(cmd[2:])
    return cmd[-1].split("& ", 1)[-1].replace("'", "")


def pasos(accion: str) -> list[list[str]]:
    """Comandos de la acción. «Preparar» se adapta: si las VM ya están encendidas solo renueva las URL y despliega."""
    if accion != "preparar":
        return COMANDOS[accion]
    encendidas = [n for n, p in VMS.items() if puerto_abierto(p)]
    if len(encendidas) == len(VMS):
        TAREA["lineas"].append("Las tres VM ya están encendidas: se renuevan las URL y se vuelve a desplegar.")
        return COMANDOS["preparar"][1:]
    if encendidas:                                 # a medias: iniciar_cluster.ps1 fallaría por puertos ocupados
        TAREA["lineas"].append(f"Solo está encendido {', '.join(encendidas)}: se apaga todo y se enciende de nuevo.")
        return COMANDOS["detener"] + COMANDOS["preparar"]
    return COMANDOS["preparar"]


def correr_tarea(accion: str) -> None:
    env = os.environ | {"PYTHONIOENCODING": "utf-8"}
    codigo = 0
    try:
        for cmd in pasos(accion):
            TAREA["lineas"].append(f"▶ {mostrar_comando(cmd)}")
            # La salida va a un archivo y no a una tubería: QEMU, lanzado por iniciar_cluster.ps1, heredaría la
            # tubería y la dejaría abierta mientras la VM viva, y la lectura no terminaría nunca.
            # El proceso escribe con su propio manejador y aquí se lee con otro (cada uno con su posición).
            fd, ruta = tempfile.mkstemp(prefix="panel_", suffix=".log")
            os.close(fd)
            with open(ruta, "ab") as salida, open(ruta, "rb") as f:
                p = subprocess.Popen(cmd, cwd=RAIZ, stdout=salida, stderr=subprocess.STDOUT, env=env,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                resto = b""
                while True:
                    terminado = p.poll() is not None
                    nuevo = f.read()
                    resto += nuevo
                    *completas, resto = resto.split(b"\n")
                    TAREA["lineas"] += [x.decode("utf-8", "replace").rstrip("\r") for x in completas]
                    if terminado:
                        break
                    time.sleep(0.2)
                if resto:
                    TAREA["lineas"].append(resto.decode("utf-8", "replace").rstrip("\r"))
            try:
                os.remove(ruta)
            except OSError:
                pass                                # QEMU puede seguir con el archivo abierto; queda en %TEMP%
            codigo = p.returncode
            if codigo:
                TAREA["lineas"].append(f"[terminó con código {codigo}]")
                break
    except Exception as e:
        TAREA["lineas"].append(f"[error: {e}]")
        codigo = -1
    finally:
        TAREA.update(activa=False, codigo=codigo, fin=time.time())
        CANDADO_TAREA.release()


@app.post("/api/tarea/{accion}")
def iniciar_tarea(accion: str) -> dict:
    if accion not in COMANDOS:
        raise HTTPException(404, "acción desconocida")
    if not CANDADO_TAREA.acquire(blocking=False):
        raise HTTPException(409, f"Ya está corriendo «{TAREA['accion']}»; espera a que termine.")
    TAREA.update(id=TAREA["id"] + 1, accion=accion, activa=True, lineas=[], codigo=None, inicio=time.time(), fin=None)
    threading.Thread(target=correr_tarea, args=(accion,), daemon=True).start()
    return {"id": TAREA["id"]}


@app.get("/api/tarea")
def ver_tarea(desde: int = 0) -> dict:
    fin = TAREA["fin"] or time.time()
    return {"id": TAREA["id"], "accion": TAREA["accion"], "activa": TAREA["activa"], "codigo": TAREA["codigo"],
            "segundos": None if TAREA["inicio"] is None else round(fin - TAREA["inicio"], 1),
            "total": len(TAREA["lineas"]), "lineas": TAREA["lineas"][desde:]}


app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True), name="web")

if __name__ == "__main__":
    print(f"Panel en http://127.0.0.1:{PUERTO}  (Ctrl+C para detener)")
    uvicorn.run(app, host="127.0.0.1", port=PUERTO, log_level="warning")
