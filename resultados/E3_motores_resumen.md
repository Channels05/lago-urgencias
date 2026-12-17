# E3 — Misma consulta en cada motor (14-12-2026 17:43)

Serie semanal de atenciones respiratorias (id_causa = 2) por región, año y semana sobre las 52.101.108 filas. Referencia: DuckDB sobre Parquet (6704 filas de resultado).

| Motor | n | Mediana (s) | Mín-máx (s) | Idéntico a la referencia | Filas/s (mediana) |
|---|---|---|---|---|---|
| DuckDB, Parquet local | 5 | 0,29 | 0,28-0,30 | sí | 181.536.962 |
| DuckDB, Parquet desde MinIO | 5 | 0,92 | 0,90-1,71 | sí | 56.508.794 |
| Pandas + pyarrow, Parquet local | 5 | 1,51 | 1,47-1,56 | sí | 34.572.733 |
| Spark local[*] desde MinIO | 5 | 3,02 | 2,41-11,13 | sí | 17.263.455 |
| Clúster propio, 2 worker(s) en VM (csv.gz desde MinIO) | 5 | 155,35 | 116,11-178,01 | sí | 335.370 |
| Clúster propio, 1 worker(s) en VM (csv.gz desde MinIO) | 5 | 247,98 | 201,44-273,53 | sí | 210.105 |

Notas: Spark corre en un contenedor (local[*]) y no cuenta el arranque de la JVM. El clúster propio lee csv.gz con la biblioteca estándar de Python en VM de 256 MB y 1 vCPU, descargando cada partición desde MinIO; su tiempo va desde el inventario hasta el reduce. La primera serie (7-dic, una corrida por caso) quedó en resultados/E3_primera_serie/.
