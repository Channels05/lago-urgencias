"""Carga y verifica el data lake en MinIO (bucket `lago-urgencias`).

    python herramientas/lago.py subir                 # sube lo que falte o haya cambiado
    python herramientas/lago.py verificar             # tamaño y SHA-256 guardado de cada objeto, contra los manifiestos
    python herramientas/lago.py verificar --profunda  # además descarga cada objeto y recalcula su SHA-256
    python herramientas/lago.py listar                # resumen por zona del lago
    python herramientas/lago.py urls --host 10.0.2.2:9100   # manifiesto con URLs prefirmadas para los workers

`urls` escribe datos/particiones/manifiesto_minio_<host>.json: el manifiesto de las particiones csv.gz con, en
cada una, una URL GET prefirmada (vence en --horas). Los workers descargan con esa URL y nunca reciben la clave
de MinIO. Desde las VM de QEMU el anfitrión es 10.0.2.2; para pruebas en el anfitrión, 127.0.0.1:9100.

Zonas del lago (prefijos del bucket):
  crudo/deis/                         los 16 ZIP originales del DEIS y SHA256SUMS.txt, sin tocar
  urgencias/csv-gz/region-anio/       128 particiones PFURG1 (las leen los workers de las VM) + manifiesto.json
  urgencias/parquet/region-anio/      las mismas 128 en Parquet (Spark, DuckDB, Pandas) + manifiesto.json

Cada objeto lleva su SHA-256 en los metadatos (x-amz-meta-sha256). Lo que se verifica sale siempre de los
manifiestos locales y de SHA256SUMS.txt, no de lo que diga MinIO. Credenciales: .env (ver env.example).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

RAIZ = Path(__file__).resolve().parents[1]
BUCKET = "lago-urgencias"
ENDPOINT = "http://127.0.0.1:9100"
CRUDO = RAIZ / "datos" / "crudos" / "deis"
ZONAS = {
    "urgencias/csv-gz/region-anio/": RAIZ / "datos" / "particiones" / "urgencias-region-anio",
    "urgencias/parquet/region-anio/": RAIZ / "datos" / "particiones" / "urgencias-region-anio-parquet",
}


def leer_env() -> dict:
    env = {}
    for linea in (RAIZ / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in linea and not linea.lstrip().startswith("#"):
            k, v = linea.split("=", 1)
            env[k.strip()] = v.strip()
    return env


def cliente(endpoint: str = ENDPOINT):
    env = leer_env()
    return boto3.client("s3", endpoint_url=endpoint, aws_access_key_id=env["MINIO_ROOT_USER"],
                        aws_secret_access_key=env["MINIO_ROOT_PASSWORD"], region_name="us-east-1",
                        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}))


def esperado() -> list[tuple[str, Path, int, str]]:
    """(clave, archivo local, bytes, sha256) de todo lo que debe estar en el lago, según manifiestos y SHA256SUMS."""
    items = []
    for linea in (CRUDO / "SHA256SUMS.txt").read_text(encoding="utf-8").split("\n"):
        if linea.strip():
            sha, nombre = linea.split(maxsplit=1)
            ruta = CRUDO / "zip" / nombre.lstrip("*").strip()
            items.append((f"crudo/deis/{ruta.name}", ruta, ruta.stat().st_size, sha))
    sums = CRUDO / "SHA256SUMS.txt"
    items.append(("crudo/deis/SHA256SUMS.txt", sums, sums.stat().st_size, sha256(sums)))
    for prefijo, carpeta in ZONAS.items():
        m = json.loads((carpeta / "manifiesto.json").read_text(encoding="utf-8"))
        for e in m["particiones"]:
            items.append((prefijo + e["archivo"], carpeta / e["archivo"], e["bytes"], e["sha256"]))
        man = carpeta / "manifiesto.json"
        items.append((prefijo + "manifiesto.json", man, man.stat().st_size, sha256(man)))
    return items


def sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def cabecera(s3, clave: str) -> dict | None:
    try:
        return s3.head_object(Bucket=BUCKET, Key=clave)
    except ClientError as e:
        if e.response["Error"]["Code"] in ("404", "NoSuchKey", "NotFound"):
            return None
        raise


def subir() -> int:
    s3 = cliente()
    try:
        s3.head_bucket(Bucket=BUCKET)
    except ClientError:
        s3.create_bucket(Bucket=BUCKET)
        print(f"Bucket {BUCKET} creado")
    items, subidos, saltados, mb, t0 = esperado(), 0, 0, 0.0, time.perf_counter()
    for clave, ruta, n, sha in items:
        if sha256(ruta) != sha:
            sys.exit(f"ERROR: {ruta} no coincide con su manifiesto; no se sube")
        h = cabecera(s3, clave)
        if h and h["ContentLength"] == n and h.get("Metadata", {}).get("sha256") == sha:
            saltados += 1
            continue
        s3.upload_file(str(ruta), BUCKET, clave, ExtraArgs={"Metadata": {"sha256": sha}})
        subidos, mb = subidos + 1, mb + n / 1e6
        print(f"\rsubidos {subidos}: {clave}" + " " * 20, end="", flush=True)
    print(f"\n{subidos} subidos ({mb:.1f} MB), {saltados} ya estaban | {time.perf_counter() - t0:.1f} s")
    return verificar(profunda=False)


def verificar(profunda: bool) -> int:
    s3, malos, t0 = cliente(), [], time.perf_counter()
    items = esperado()
    for clave, _, n, sha in items:
        h = cabecera(s3, clave)
        if h is None:
            malos.append(f"falta {clave}")
            continue
        if h["ContentLength"] != n or h.get("Metadata", {}).get("sha256") != sha:
            malos.append(f"metadatos distintos {clave}")
            continue
        if profunda:
            hsh = hashlib.sha256()
            for b in s3.get_object(Bucket=BUCKET, Key=clave)["Body"].iter_chunks(1 << 20):
                hsh.update(b)
            if hsh.hexdigest() != sha:
                malos.append(f"contenido distinto {clave}")
    for m in malos:
        print("FALLA", m)
    modo = "descargando y recalculando el SHA-256" if profunda else "tamaño y SHA-256 en metadatos"
    print(f"Verificación ({modo}): {len(items) - len(malos)}/{len(items)} OK | {time.perf_counter() - t0:.1f} s")
    return 1 if malos else 0


def urls(host: str, horas: float) -> int:
    origen = RAIZ / "datos" / "particiones" / "urgencias-region-anio"
    m = json.loads((origen / "manifiesto.json").read_text(encoding="utf-8"))
    s3 = cliente(f"http://{host}")       # firmar no conecta: la URL queda a nombre del host que usarán los workers
    prefijo = next(k for k, v in ZONAS.items() if v == origen)
    for e in m["particiones"]:
        e["url"] = s3.generate_presigned_url("get_object", Params={"Bucket": BUCKET, "Key": prefijo + e["archivo"]},
                                             ExpiresIn=int(horas * 3600))
    m["origen_datos"] = {"bucket": BUCKET, "prefijo": prefijo, "host": host, "vence_en_horas": horas,
                         "generado": time.strftime("%Y-%m-%dT%H:%M:%S")}
    salida = RAIZ / "datos" / "particiones" / f"manifiesto_minio_{host.replace(':', '_')}.json"
    salida.write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
    print(f"{len(m['particiones'])} URLs prefirmadas para {host}, vencen en {horas:g} h -> {salida.relative_to(RAIZ)}")
    return 0


def listar() -> int:
    s3, zonas = cliente(), {}
    for pag in s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET):
        for o in pag.get("Contents", []):
            z = o["Key"].rsplit("/", 1)[0] + "/"
            n, b = zonas.get(z, (0, 0))
            zonas[z] = (n + 1, b + o["Size"])
    for z, (n, b) in sorted(zonas.items()):
        print(f"{z:<34} {n:>4} objetos {b / 1e6:>9.1f} MB")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("accion", choices=["subir", "verificar", "listar", "urls"])
    ap.add_argument("--profunda", action="store_true", help="con verificar: descargar y recalcular cada SHA-256")
    ap.add_argument("--host", default="10.0.2.2:9100", help="con urls: host:puerto de MinIO visto por los workers")
    ap.add_argument("--horas", type=float, default=24, help="con urls: vigencia de las URLs")
    a = ap.parse_args()
    sys.exit({"subir": subir, "listar": listar, "urls": lambda: urls(a.host, a.horas)}
             .get(a.accion, lambda: verificar(a.profunda))())
