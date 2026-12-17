# E4 — Tolerancia a fallas con reasignación

Condiciones: siempre enchufado; CPU al 121 % del nominal (mediana de 156 muestras cada 5 s, mín 80 %, máx 155 %), 2026-11-24T20:34:41 a 2026-11-24T20:47:41.


Esquema region-anio (49 tareas), 2 workers con réplica 2, falla a 1,5 s del inicio.

| caso | n | mediana | min | max | timeout | reintentos_mediana | completas | identicas | costo_extra_s |
|---|---|---|---|---|---|---|---|---|---|
| sin_falla | 5 | 1.890 | 1.598 | 3.570 | 5.000 | 0.000 | 5 | 5 | 0.000 |
| detenido | 5 | 2.473 | 2.066 | 4.910 | 5.000 | 1.000 | 5 | 5 | 0.583 |
| congelado | 5 | 6.247 | 6.197 | 6.352 | 5.000 | 1.000 | 5 | 5 | 4.357 |
| congelado_t2 | 5 | 3.320 | 3.286 | 3.666 | 2.000 | 1.000 | 5 | 5 | 1.431 |
| corrupta | 5 | 3.814 | 3.370 | 6.210 | 5.000 | 48.000 | 5 | 5 | 1.924 |
