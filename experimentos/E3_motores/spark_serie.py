"""E3 con Spark: la misma serie semanal que el motor propio, leyendo el Parquet del lago desde MinIO (S3A).

    docker compose --profile job run --rm spark /opt/spark/bin/spark-submit --master "local[*]" \
        --driver-memory 3g /opt/e3/spark_serie.py --repeticiones 3

Cada repetición mide desde leer en MinIO hasta tener el resultado en el driver (no cuenta el arranque de la JVM).
Escribe salida/spark_serie.csv (la última repetición) y una línea JSON por repetición en salida/spark_tiempos.jsonl.
"""
import argparse
import csv
import json
import os
import time

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

ap = argparse.ArgumentParser()
ap.add_argument("--repeticiones", type=int, default=3)
ap.add_argument("--id-causa", type=int, default=2)
a = ap.parse_args()

spark = (SparkSession.builder.appName("E3-serie-semanal")
         .config("spark.hadoop.fs.s3a.endpoint", os.environ["S3_ENDPOINT"])
         .config("spark.hadoop.fs.s3a.access.key", os.environ["S3_ACCESS_KEY"])
         .config("spark.hadoop.fs.s3a.secret.key", os.environ["S3_SECRET_KEY"])
         .config("spark.hadoop.fs.s3a.path.style.access", "true")
         .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false")
         .config("spark.sql.shuffle.partitions", "16")
         .getOrCreate())
spark.sparkContext.setLogLevel("WARN")
ruta = "s3a://lago-urgencias/urgencias/parquet/region-anio/*.parquet"   # sin el manifiesto.json
os.makedirs("/opt/e3/salida", exist_ok=True)

for i in range(1, a.repeticiones + 1):
    t0 = time.perf_counter()
    filas = (spark.read.parquet(ruta).where(F.col("id_causa") == a.id_causa)
             .groupBy("region", "anio", "semana").agg(F.sum("cantidad").alias("cantidad"))
             .orderBy("region", "anio", "semana").collect())
    t = time.perf_counter() - t0
    with open("/opt/e3/salida/spark_tiempos.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"motor": "Spark 3.5.3 local[*] (S3A desde MinIO)", "repeticion": i, "segundos": round(t, 3),
                            "filas_resultado": len(filas), "nucleos": os.cpu_count()}) + "\n")
    print(f"repetición {i}: {t:.2f} s, {len(filas)} filas", flush=True)

with open("/opt/e3/salida/spark_serie.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["region", "anio", "semana", "cantidad"])
    w.writerows([r["region"], r["anio"], r["semana"], r["cantidad"]] for r in filas)
spark.stop()
