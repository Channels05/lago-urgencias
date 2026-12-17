# E3 — Misma consulta en cada motor (primera serie, 07-12-2026 19:04)

Serie semanal de atenciones respiratorias (id_causa = 2) por región, año y semana sobre las 52.101.108 filas. Referencia: DuckDB sobre Parquet (6704 filas de resultado).

| Motor | n | Mediana (s) | Mín-máx (s) | Idéntico a la referencia | Filas/s (mediana) |
|---|---|---|---|---|---|
| DuckDB, Parquet local | 3 | 0,28 | 0,28-0,28 | sí | 185.413.196 |
| DuckDB, Parquet desde MinIO | 3 | 1,31 | 1,21-1,53 | sí | 39.893.651 |
| Pandas + pyarrow, Parquet local | 3 | 1,41 | 1,33-1,50 | sí | 37.056.265 |
| Spark local[*] desde MinIO | 3 | 3,41 | 2,89-11,66 | sí | 15.274.438 |
| Clúster propio, 2 worker(s) en VM (csv.gz desde MinIO) | 1 | 161,16 | 161,16-161,16 | sí | 323.290 |
| Clúster propio, 1 worker(s) en VM (csv.gz desde MinIO) | 1 | 209,76 | 209,76-209,76 | sí | 248.378 |

Notas: Spark corre en un contenedor (local[*]) y no cuenta el arranque de la JVM. El clúster propio lee csv.gz con la biblioteca estándar de Python en VM de 256 MB y 1 vCPU, descargando cada partición desde MinIO; su tiempo va desde el inventario hasta el reduce. Primera serie: falta repetir (5 por caso) en E3 definitivo.
