# E2 — Granularidad de las particiones

> PROVISIONAL: medido con batería (CPU al 41 % del nominal al final). Comparar solo casos medidos intercalados; repetir enchufado.

Corridas idénticas a Pandas: 30 de 30.

## Particionar en el anfitrión (s)

| esquema | n | mediana | min | max | archivos | bytes |
|---|---|---|---|---|---|---|
| region | 3 | 4.443 | 4.378 | 4.454 | 17 | 2226038 |
| region-anio | 3 | 4.990 | 4.877 | 4.996 | 49 | 2247679 |
| region-semana | 3 | 34.702 | 30.897 | 50.634 | 2444 | 3268047 |

## Consulta en el clúster (t_total, s)

| esquema | escenario | n | mediana | min | max |
|---|---|---|---|---|---|
| region | local | 5 | 2.580 | 2.551 | 2.649 |
| region | distribuido | 5 | 1.578 | 1.513 | 1.625 |
| region-anio | local | 5 | 8.982 | 8.437 | 9.358 |
| region-anio | distribuido | 5 | 5.315 | 5.092 | 5.385 |
| region-semana | local | 5 | 3.273 | 3.190 | 3.396 |
| region-semana | distribuido | 5 | 8.521 | 8.240 | 8.604 |

## Speedup con 2 workers y costo por tarea

| esquema | distribuido | local | speedup | eficiencia | ms_por_tarea_local | ms_por_tarea_distribuido |
|---|---|---|---|---|---|---|
| region | 1.578 | 2.580 | 1.635 | 0.818 | 151.777 | 92.811 |
| region-anio | 5.315 | 8.982 | 1.690 | 0.845 | 183.299 | 108.474 |
| region-semana | 8.521 | 3.273 | 0.384 | 0.192 | 1.339 | 3.486 |
