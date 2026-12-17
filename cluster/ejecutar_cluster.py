"""Despliega el motor en el clúster QEMU, corre consultas y provoca fallas reales.

Con el clúster encendido (cluster/iniciar_cluster.ps1):
    python cluster/ejecutar_cluster.py desplegar --esquema region-anio
    python cluster/ejecutar_cluster.py correr --filtro categoria=Respiratoria
    python cluster/ejecutar_cluster.py correr --escenario local --filtro categoria=Respiratoria
    python cluster/ejecutar_cluster.py falla --tipo detenido     # se mata el worker de nodo2 a mitad de la consulta
    python cluster/ejecutar_cluster.py falla --tipo congelado    # se congela la VM nodo2 entera (monitor de QEMU: stop)
    python cluster/ejecutar_cluster.py falla --tipo corrupta     # una réplica de nodo2 con un byte cambiado

Cada acción deja un log en evidencias/ y el resultado y los intentos en
resultados/crudos/. El resultado se compara con Pandas (datos/crudos/).

Modo MinIO (proyecto final, etapa 2): --origen minio en cada acción.
    python herramientas/lago.py urls --host 10.0.2.2:9100       # URLs prefirmadas (vencen en 24 h)
    python cluster/ejecutar_cluster.py desplegar --origen minio
    python cluster/ejecutar_cluster.py correr --origen minio --filtro id_causa=2 [--workers-n 1]
    python cluster/ejecutar_cluster.py falla --origen minio --tipo detenido|congelado
  Las VM no reciben particiones ni claves: nodo0 recibe el manifiesto con URLs y cada worker descarga la partición
  de cada tarea desde MinIO (10.0.2.2:9100 es el anfitrión visto desde QEMU). Se compara con DuckDB sobre Parquet.

Distribución (modo disco): con dos workers y réplica 2, nodo1 y nodo2 tienen todas las
particiones. nodo0 (coordinador) recibe el manifiesto y también todas las
particiones, para la referencia secuencial (--escenario local).
"""
from __future__ import annotations

import argparse
import json
import shlex
import shutil
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(RAIZ / "motor"))
import particiones as P  # noqa: E402

sys.path.insert(0, str(RAIZ / "herramientas"))
import referencia as REF  # noqa: E402

VM = Path.home() / "Desktop" / "TRABAJO-2-INFRAESTRUCTURA" / "guia-2" / "experimentos" / "D_cluster_qemu" / "vm"
CLAVE = VM / "ssh" / "id_ed25519"
PUERTOS = {"nodo0": 2220, "nodo1": 2221, "nodo2": 2222}
MONITOR = {"nodo0": 4560, "nodo1": 4561, "nodo2": 4562}
WORKERS = ["nodo1=10.0.2.2:9001", "nodo2=10.0.2.2:9002"]
GIT_BIN = Path(r"C:\Program Files\Git\usr\bin")
SSH = str(GIT_BIN / "ssh.exe") if (GIT_BIN / "ssh.exe").exists() else shutil.which("ssh")
SCP = str(GIT_BIN / "scp.exe") if (GIT_BIN / "scp.exe").exists() else shutil.which("scp")
OPCIONES = ["-i", str(CLAVE), "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
            "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR"]
CASA = "/home/alumno"
MOTOR = ["particiones.py", "consultas.py", "worker.py", "coordinator.py"]
CRUDOS = RAIZ / "resultados" / "crudos"
EVIDENCIAS = RAIZ / "evidencias"
CSV_ORIGEN = RAIZ / "datos" / "crudos" / "urgencias_chile_2024_2026.csv"
MANIFIESTO_MINIO = RAIZ / "datos" / "particiones" / "manifiesto_minio_10.0.2.2_9100.json"
DESPLEGADO = RAIZ / "datos" / "particiones" / "manifiesto_minio_desplegado.json"   # lo que tiene nodo0 ahora
ORIGEN = {"modo": "disco"}   # se fija con --origen
ULTIMA: dict = {}   # rutas de la última corrida (para --resumen-json)


class Registro:
    def __init__(self, nombre: str) -> None:
        EVIDENCIAS.mkdir(parents=True, exist_ok=True)
        self.ruta = EVIDENCIAS / f"{nombre}_{datetime.now():%Y%m%d_%H%M}.log"
        self.f = self.ruta.open("w", encoding="utf-8")

    def __call__(self, texto: str = "") -> None:
        print(texto, flush=True)
        self.f.write(texto + "\n")
        self.f.flush()


def ssh(nodo: str, comando: str, timeout: float = 300, comprobar: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run([SSH, *OPCIONES, "-p", str(PUERTOS[nodo]), "alumno@127.0.0.1", comando],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    if comprobar and r.returncode != 0:
        raise RuntimeError(f"{nodo}: '{comando}' falló ({r.returncode}): {r.stderr.strip()}")
    return r


def esperar_ssh(log: Registro, limite_s: float = 120) -> None:
    """Recién encendidas, las VM saludan por SSH antes de aceptar comandos (08-12: el despliegue falló con 255).
    Se espera a que cada nodo ejecute `true`; el código 255 es un error del propio ssh, no del comando."""
    fin = time.monotonic() + limite_s
    for nodo in PUERTOS:
        t0 = time.monotonic()
        while (r := ssh(nodo, "true", timeout=20, comprobar=False)).returncode != 0:
            if time.monotonic() > fin:
                raise RuntimeError(f"{nodo}: no acepta SSH tras {limite_s:.0f} s ({r.stderr.strip()})")
            time.sleep(3)
        if time.monotonic() - t0 > 1:
            log(f"  {nodo}: SSH listo tras {time.monotonic() - t0:.0f} s de espera")


def scp_a(nodo: str, archivos: list[Path], destino: str) -> None:
    for i in range(0, len(archivos), 60):          # en tandas: la línea de comandos de Windows tiene límite
        subprocess.run([SCP, *OPCIONES, "-q", "-P", str(PUERTOS[nodo]), *map(str, archivos[i:i + 60]),
                        f"alumno@127.0.0.1:{destino}"], stdin=subprocess.DEVNULL, check=True,
                       capture_output=True, timeout=300)


def scp_desde(nodo: str, remoto: str, local: Path) -> None:
    subprocess.run([SCP, *OPCIONES, "-q", "-P", str(PUERTOS[nodo]), f"alumno@127.0.0.1:{remoto}", str(local)],
                   stdin=subprocess.DEVNULL, check=True, capture_output=True, timeout=120)


def monitor(nodo: str, orden: str) -> None:
    """Envía una orden al monitor de QEMU de la VM (stop = congelar la VM entera, cont = reanudar)."""
    with socket.create_connection(("127.0.0.1", MONITOR[nodo]), timeout=5) as c:
        c.settimeout(2)
        try:
            c.recv(4096)                     # saludo del monitor
        except socket.timeout:
            pass
        c.sendall(orden.encode() + b"\n")
        time.sleep(0.3)


def iniciar_workers() -> None:
    datos = f"--origen minio --cache {CASA}/cache" if ORIGEN["modo"] == "minio" else f"--datos {CASA}/particiones"
    for nodo in ("nodo1", "nodo2"):
        ssh(nodo, "pkill -f 'worker[.]py' ; true")
        ssh(nodo, f"cd {CASA}/motor && nohup python3 worker.py {datos} --nombre {nodo} "
                  f">>{CASA}/worker.log 2>&1 </dev/null &")
    time.sleep(1.0)
    for nodo in ("nodo1", "nodo2"):
        ssh(nodo, "pgrep -f 'worker[.]py' >/dev/null")


def coordinar(args: str, timeout: float = 600) -> subprocess.CompletedProcess:
    man = f"{CASA}/lago/manifiesto_minio.json" if ORIGEN["modo"] == "minio" else f"{CASA}/particiones/manifiesto.json"
    return ssh("nodo0", f"cd {CASA}/motor && python3 coordinator.py --manifiesto {man} "
                        f"{args}", timeout=timeout, comprobar=False)


def referencia(filtro: dict) -> pd.DataFrame:
    df = pd.read_csv(CSV_ORIGEN, encoding="utf-8-sig")
    for c, v in filtro.items():
        df = df[df[c].astype(str) == v]
    return (df.groupby(["region", "anio", "semana"], as_index=False)["cantidad"].sum()
            .sort_values(["region", "anio", "semana"]).reset_index(drop=True))


def traer_y_comparar(etiqueta: str, filtro: dict, log: Registro) -> bool:
    CRUDOS.mkdir(parents=True, exist_ok=True)
    marca = f"{etiqueta}_{datetime.now():%Y%m%d_%H%M%S}"
    local_csv, local_log = CRUDOS / f"cluster_{marca}.csv", CRUDOS / f"cluster_{marca}_intentos.jsonl"
    scp_desde("nodo0", f"{CASA}/intentos.jsonl", local_log)
    ULTIMA.update(intentos=local_log, igual=False)
    try:
        scp_desde("nodo0", f"{CASA}/resultado.csv", local_csv)
    except subprocess.CalledProcessError:
        log("  (no hay resultado.csv: la consulta no terminó completa)")
        return False
    if ORIGEN["modo"] == "minio":
        archivos = [e["archivo"] for e in json.loads(DESPLEGADO.read_text(encoding="utf-8"))["particiones"]]
        igual, n = REF.comparar(local_csv, filtro, archivos)
        log(f"  comparación con DuckDB sobre Parquet: {'IDÉNTICO' if igual else 'DISTINTO'} ({n} filas) -> {local_csv.name}")
        ULTIMA["igual"] = igual
        return igual
    r = pd.read_csv(local_csv).sort_values(["region", "anio", "semana"]).reset_index(drop=True)
    ref = referencia(filtro)
    igual = r.equals(ref.astype(r.dtypes.to_dict()))
    log(f"  comparación con Pandas: {'IDÉNTICO' if igual else 'DISTINTO'} ({len(r)} filas) -> {local_csv.name}")
    ULTIMA["igual"] = igual
    return igual


def desplegar_minio(log: Registro, anio: str | None = None) -> None:
    m = json.loads(MANIFIESTO_MINIO.read_text(encoding="utf-8"))
    if anio:   # versión corta (p. ej. para una demo en vivo): solo las particiones de ese año
        m["particiones"] = [e for e in m["particiones"] if str(e["clave"]["anio"]) == anio]
        m["total_filas"] = sum(e["filas"] for e in m["particiones"])
        m["total_cantidad"] = sum(e["suma_cantidad"] for e in m["particiones"])
        log(f"Solo el año {anio}")
    DESPLEGADO.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    log(f"Modo MinIO: {len(m['particiones'])} particiones, {m['total_filas']:,} filas; URLs para "
        f"{m['origen_datos']['host']} generadas {m['origen_datos']['generado']} (vencen en {m['origen_datos']['vence_en_horas']:g} h)")
    prueba = ("import json, hashlib, urllib.request, time; m = json.load(open('/tmp/m.json')); "
              "e = max(m['particiones'], key=lambda x: x['bytes']); t = time.time(); "
              "b = urllib.request.urlopen(e['url'], timeout=60).read(); "
              "print(e['archivo'], len(b) == e['bytes'] and hashlib.sha256(b).hexdigest() == e['sha256'], "
              "f'{len(b) / 1e6:.1f} MB en {time.time() - t:.2f} s')")
    for nodo in PUERTOS:
        t0 = time.perf_counter()
        ssh(nodo, f"pkill -f 'worker[.]py' ; rm -rf {CASA}/motor {CASA}/cache {CASA}/lago ; "
                  f"mkdir -p {CASA}/motor {CASA}/cache {CASA}/lago")
        scp_a(nodo, [RAIZ / "motor" / f for f in MOTOR], f"{CASA}/motor/")
        scp_a(nodo, [DESPLEGADO], "/tmp/m.json")
        r = ssh(nodo, f"python3 -c {shlex.quote(prueba)}")   # ¿la VM llega a MinIO y la descarga calza?
        if nodo == "nodo0":
            ssh(nodo, f"mv /tmp/m.json {CASA}/lago/manifiesto_minio.json")
        else:
            ssh(nodo, "rm -f /tmp/m.json")                     # los workers no se quedan con las URLs
        log(f"  {nodo}: motor copiado; descarga de prueba desde MinIO: {r.stdout.strip()} "
            f"({time.perf_counter() - t0:.1f} s)")
    iniciar_workers()
    log("  workers iniciados en nodo1 y nodo2 (puerto 9000), leyendo desde MinIO")


def accion_desplegar(a, log: Registro) -> None:
    esperar_ssh(log)
    if ORIGEN["modo"] == "minio":
        return desplegar_minio(log, a.anio)
    origen = RAIZ / "datos" / "particiones" / a.esquema
    m = P.verificar_todo(origen)
    archivos = [origen / e["archivo"] for e in m["particiones"]]   # sin ruta_larga: scp no entiende ese prefijo
    log(f"Esquema {a.esquema}: {len(archivos)} particiones, {m['total_filas']:,} filas (verificadas en el anfitrión)")
    for nodo in PUERTOS:
        t0 = time.perf_counter()
        ssh(nodo, f"pkill -f 'worker[.]py' ; rm -rf {CASA}/motor {CASA}/particiones ; "
                  f"mkdir -p {CASA}/motor {CASA}/particiones")
        scp_a(nodo, [RAIZ / "motor" / f for f in MOTOR], f"{CASA}/motor/")
        scp_a(nodo, archivos, f"{CASA}/particiones/")
        if nodo == "nodo0":
            scp_a(nodo, [origen / "manifiesto.json"], f"{CASA}/particiones/")
        # verificación en el propio nodo, con el mismo código que usa el worker
        prueba = ("import sys; sys.path.insert(0, 'motor'); import particiones as P, pathlib, json; "
                  "m = json.load(open('/tmp/m.json')); "
                  "[P.verificar_particion(pathlib.Path('particiones'), e) for e in m['particiones']]; "
                  "print(len(m['particiones']), 'particiones verificadas')")
        scp_a(nodo, [origen / "manifiesto.json"], "/tmp/m.json")
        r = ssh(nodo, f"cd {CASA} && python3 -c {shlex.quote(prueba)}")
        log(f"  {nodo}: {r.stdout.strip()} ({time.perf_counter() - t0:.1f} s)")
    iniciar_workers()
    log("  workers iniciados en nodo1 y nodo2 (puerto 9000)")


def accion_correr(a, log: Registro) -> bool:
    filtro = dict(f.split("=", 1) for f in a.filtro)
    if a.escenario == "local" and ORIGEN["modo"] == "minio":
        raise SystemExit("en modo minio la referencia secuencial es --workers-n 1")
    extra = f"--escenario local --datos {CASA}/particiones" if a.escenario == "local" \
        else "--workers " + " ".join(WORKERS[:a.workers_n])
    args = (f"{extra} --consulta serie_semanal --timeout {a.timeout} --salida {CASA}/resultado.csv "
            f"--log {CASA}/intentos.jsonl --etiqueta {shlex.quote(a.etiqueta or a.escenario)} "
            + (("--filtro " + " ".join(shlex.quote(f) for f in a.filtro)) if a.filtro else ""))
    ssh("nodo0", f"rm -f {CASA}/resultado.csv {CASA}/intentos.jsonl")
    t0 = time.perf_counter()
    r = coordinar(args)
    log(f"$ coordinator.py {args}")
    log(r.stdout.rstrip() + (("\n" + r.stderr.rstrip()) if r.stderr.strip() else ""))
    log(f"  (tiempo visto desde el anfitrión, con SSH: {time.perf_counter() - t0:.2f} s)")
    return traer_y_comparar(a.etiqueta or a.escenario, filtro, log)


def accion_falla(a, log: Registro) -> bool:
    f0 = "id_causa=2" if ORIGEN["modo"] == "minio" else "categoria=Respiratoria"
    a.filtro, a.escenario, a.etiqueta, a.workers_n = [f0], "distribuido", f"falla_{a.tipo}", 2
    iniciar_workers()
    if a.tipo == "corrupta" and ORIGEN["modo"] == "minio":
        raise SystemExit("en modo minio no hay réplicas en disco que dañar: la descarga se verifica con SHA-256")
    if a.tipo == "corrupta":
        # «Disco dañado» en nodo2: un byte cambiado en CADA réplica (mismo tamaño). Con
        # planificación pull no se sabe qué réplica toma cada tarea; así nodo2 se topa
        # con un archivo dañado en cualquier tarea que tome y debe rechazarla.
        cambio = (f"import glob\nfor p in glob.glob('{CASA}/particiones/*.csv.gz'):\n"
                  f"    b=bytearray(open(p,'rb').read()); b[len(b)//2]^=1; open(p,'wb').write(b)")
        ssh("nodo2", f"rm -rf /tmp/respaldo && cp -r {CASA}/particiones /tmp/respaldo && "
                     f"python3 -c {shlex.quote(cambio)}")
        log("Se cambió un byte en cada partición de nodo2 (mismo tamaño): disco dañado.")
        ok = accion_correr(a, log)
        ssh("nodo2", f"rm -rf {CASA}/particiones && mv /tmp/respaldo {CASA}/particiones")
        log("  particiones de nodo2 restauradas")
        return ok

    # detenido / congelado: la falla ocurre a mitad de la consulta
    def provocar() -> None:
        time.sleep(a.retraso)
        if a.tipo == "detenido":
            ssh("nodo2", "pkill -9 -f 'worker[.]py'")
            log(f"  [+{a.retraso:.1f} s] worker de nodo2 detenido con pkill -9")
        else:
            monitor("nodo2", "stop")
            log(f"  [+{a.retraso:.1f} s] VM nodo2 congelada (monitor QEMU: stop)")

    h = threading.Thread(target=provocar)
    h.start()
    ok = accion_correr(a, log)
    h.join()
    if a.tipo == "congelado":
        monitor("nodo2", "cont")
        log("  VM nodo2 reanudada (monitor QEMU: cont)")
        time.sleep(1)
        log("  últimas líneas del log de nodo2 (lo que hizo al despertar):")
        log("    " + ssh("nodo2", f"tail -4 {CASA}/worker.log").stdout.rstrip().replace("\n", "\n    "))
    iniciar_workers()
    log("  workers reiniciados")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="accion", required=True)
    d = sub.add_parser("desplegar")
    d.add_argument("--esquema", default="region-anio")
    d.add_argument("--anio", help="modo minio: desplegar solo las particiones de ese año (versión corta)")
    c = sub.add_parser("correr")
    c.add_argument("--escenario", choices=["distribuido", "local"], default="distribuido")
    c.add_argument("--filtro", nargs="*", default=[])
    c.add_argument("--timeout", type=float, default=5.0)
    c.add_argument("--etiqueta", default="")
    c.add_argument("--workers-n", type=int, choices=[1, 2], default=2, help="cuántos workers usar (speedup)")
    f = sub.add_parser("falla")
    f.add_argument("--tipo", choices=["detenido", "congelado", "corrupta"], required=True)
    f.add_argument("--retraso", type=float, default=1.0, help="segundos desde el inicio hasta la falla")
    f.add_argument("--timeout", type=float, default=5.0)
    for s in (d, c, f):
        s.add_argument("--origen", choices=["disco", "minio"], default="disco")
    for s in (c, f):
        s.add_argument("--resumen-json", type=Path, help="agrega una línea JSON con el resultado (para los experimentos)")
    a = ap.parse_args()
    ORIGEN["modo"] = a.origen
    if a.origen == "minio" and getattr(a, "timeout", None) == 5.0:
        a.timeout = 60.0   # con los datos completos una partición grande toma segundos en la VM: 5 s la daría por caída

    log = Registro(f"cluster_{a.accion}" + (f"_{a.tipo}" if a.accion == "falla" else "")
                   + ("_minio" if a.origen == "minio" else ""))
    if a.accion == "desplegar":
        accion_desplegar(a, log)
        return 0
    ok = accion_correr(a, log) if a.accion == "correr" else accion_falla(a, log)
    log(f"Evidencia: {log.ruta.relative_to(RAIZ)}")
    if a.resumen_json and "intentos" in ULTIMA:
        cab = json.loads(ULTIMA["intentos"].read_text(encoding="utf-8").splitlines()[0])
        fila = {k: v for k, v in cab.items() if k != "intentos"} | {
            "accion": a.accion, "tipo": getattr(a, "tipo", None), "igual_a_pandas": ULTIMA["igual"],
            "rechazos": sum(i["estado"] == "rechazo" for i in cab["intentos"]),
            "caidas": sum(i["estado"] == "worker_caido" for i in cab["intentos"]),
            "intentos_archivo": ULTIMA["intentos"].name, "evidencia": log.ruta.name}
        with a.resumen_json.open("a", encoding="utf-8") as fj:
            fj.write(json.dumps(fila, ensure_ascii=False) + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
