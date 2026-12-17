# E2 — Granularidad de las particiones

Condiciones: siempre enchufado; CPU al 121 % del nominal (mediana de 156 muestras cada 5 s, mín 80 %, máx 155 %), 2026-11-24T20:34:41 a 2026-11-24T20:47:41.


Corridas idénticas a Pandas: 30 de 30.

## Particionar en el anfitrión (s)

| esquema | n | mediana | min | max | archivos | bytes |
|---|---|---|---|---|---|---|
| region | 3 | 2.885 | 2.853 | 2.898 | 17 | 2226038 |
| region-anio | 3 | 3.400 | 3.397 | 3.428 | 49 | 2247679 |
| region-semana | 3 | 23.384 | 20.168 | 25.931 | 2444 | 3268047 |

## Consulta en el clúster (t_total, s)

| esquema | escenario | n | mediana | min | max |
|---|---|---|---|---|---|
| region | local | 5 | 2.652 | 2.441 | 3.277 |
| region | distribuido | 5 | 1.614 | 1.408 | 1.711 |
| region-anio | local | 5 | 2.643 | 2.408 | 4.093 |
| region-anio | distribuido | 5 | 1.624 | 1.605 | 1.863 |
| region-semana | local | 5 | 3.181 | 3.013 | 3.504 |
| region-semana | distribuido | 5 | 12.883 | 12.729 | 13.401 |

## Speedup con 2 workers y costo por tarea

| esquema | distribuido | local | speedup | eficiencia | ms_por_tarea_local | ms_por_tarea_distribuido |
|---|---|---|---|---|---|---|
| region | 1.614 | 2.652 | 1.643 | 0.822 | 155.981 | 94.922 |
| region-anio | 1.624 | 2.643 | 1.628 | 0.814 | 53.937 | 33.135 |
| region-semana | 12.883 | 3.181 | 0.247 | 0.123 | 1.301 | 5.271 |
