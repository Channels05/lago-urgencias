# E1 — Formato de las particiones

> PROVISIONAL: medido con batería (CPU al 41 % del nominal al final). Comparar solo casos medidos intercalados; repetir enchufado.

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
| csv | 5 | 2.262 | 2.020 | 2.385 |
| csv.gz | 5 | 4.079 | 3.979 | 4.244 |
| parquet-snappy | 5 | 0.554 | 0.529 | 0.593 |
| parquet-zstd | 5 | 0.564 | 0.486 | 0.617 |

## Leer + consulta serie_semanal (s)

| entorno | formato | lector | n | mediana | min | max |
|---|---|---|---|---|---|---|
| anfitrion | csv | stdlib | 5 | 2.402 | 2.361 | 2.583 |
| anfitrion | csv | pandas | 5 | 1.513 | 1.468 | 1.605 |
| anfitrion | csv | duckdb | 5 | 0.717 | 0.647 | 0.886 |
| anfitrion | csv.gz | stdlib | 5 | 2.405 | 2.193 | 2.764 |
| anfitrion | csv.gz | pandas | 5 | 1.046 | 1.017 | 1.251 |
| anfitrion | csv.gz | duckdb | 5 | 0.630 | 0.617 | 0.706 |
| anfitrion | parquet-snappy | pandas | 5 | 0.194 | 0.180 | 0.219 |
| anfitrion | parquet-snappy | duckdb | 5 | 0.015 | 0.014 | 0.016 |
| anfitrion | parquet-zstd | pandas | 5 | 0.245 | 0.215 | 0.272 |
| anfitrion | parquet-zstd | duckdb | 5 | 0.024 | 0.016 | 0.027 |
| vm_nodo1 | csv | stdlib | 5 | 2.150 | 2.011 | 2.214 |
| vm_nodo1 | csv.gz | stdlib | 5 | 2.223 | 2.136 | 2.365 |
