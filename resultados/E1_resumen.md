# E1 — Formato de las particiones

Condiciones: siempre enchufado; CPU al 121 % del nominal (mediana de 156 muestras cada 5 s, mín 80 %, máx 155 %), 2026-11-24T20:34:41 a 2026-11-24T20:47:41.


## Tamaño (17 particiones por región)

| formato | MB | veces_menor_que_csv |
|---|---|---|
| csv | 46.40 | 1.00 |
| csv.gz | 2.23 | 20.84 |
| parquet-snappy | 1.20 | 38.78 |
| parquet-zstd | 0.96 | 48.47 |

## Tiempo de escritura (s)

| formato | n | mediana | min | max |
|---|---|---|---|---|
| csv | 5 | 2.391 | 1.605 | 2.487 |
| csv.gz | 5 | 4.056 | 3.662 | 4.738 |
| parquet-snappy | 5 | 0.699 | 0.684 | 0.718 |
| parquet-zstd | 5 | 0.644 | 0.633 | 0.746 |

## Leer + consulta serie_semanal (s)

| entorno | formato | lector | n | mediana | min | max |
|---|---|---|---|---|---|---|
| anfitrion | csv | stdlib | 5 | 2.336 | 2.169 | 2.483 |
| anfitrion | csv | pandas | 5 | 1.541 | 1.253 | 1.559 |
| anfitrion | csv | duckdb | 5 | 0.635 | 0.594 | 0.675 |
| anfitrion | csv.gz | stdlib | 5 | 2.525 | 2.419 | 2.669 |
| anfitrion | csv.gz | pandas | 5 | 1.500 | 1.162 | 1.658 |
| anfitrion | csv.gz | duckdb | 5 | 0.640 | 0.606 | 0.684 |
| anfitrion | parquet-snappy | pandas | 5 | 0.257 | 0.215 | 0.299 |
| anfitrion | parquet-snappy | duckdb | 5 | 0.015 | 0.014 | 0.015 |
| anfitrion | parquet-zstd | pandas | 5 | 0.259 | 0.205 | 0.276 |
| anfitrion | parquet-zstd | duckdb | 5 | 0.015 | 0.014 | 0.022 |
| vm_nodo1 | csv | stdlib | 5 | 2.341 | 2.134 | 2.533 |
| vm_nodo1 | csv.gz | stdlib | 5 | 2.841 | 2.381 | 3.261 |
