# E4 — Tolerancia a fallas con reasignación

> PROVISIONAL: medido con batería (CPU al 41 % del nominal al final). Comparar solo casos medidos intercalados; repetir enchufado.

Esquema region-anio (49 tareas), 2 workers con réplica 2, falla a 1,5 s del inicio.

| caso | n | mediana | min | max | timeout | reintentos_mediana | completas | identicas | costo_extra_s |
|---|---|---|---|---|---|---|---|---|---|
| sin_falla | 5 | 5.139 | 1.475 | 5.337 | 5.000 | 0.000 | 5 | 5 | 0.000 |
| detenido | 5 | 8.500 | 7.510 | 8.566 | 5.000 | 1.000 | 5 | 5 | 3.361 |
| congelado | 5 | 8.649 | 8.250 | 8.841 | 5.000 | 1.000 | 5 | 5 | 3.510 |
| congelado_t2 | 5 | 8.498 | 8.394 | 8.693 | 2.000 | 1.000 | 5 | 5 | 3.358 |
| corrupta | 5 | 9.268 | 9.194 | 9.371 | 5.000 | 48.000 | 5 | 5 | 4.128 |
