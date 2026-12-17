# Protocolo coordinador ↔ worker (versión 1, implementada el 24-nov-2026)

Igual que en la Guía 2: TCP, una solicitud y una respuesta por conexión, cada una
en JSON UTF-8 terminado en salto de línea. Lo nuevo: las tareas se refieren a
**particiones** que el worker ya tiene en su disco, y cada tarea tiene un
identificador para poder reasignarla.

## Inventario (al empezar cada consulta)
```json
{"tipo": "inventario"}
{"worker": "nodo1", "estado": "ok", "particiones": ["antofagasta_2024.csv.gz", "..."]}
```
Con las respuestas, el coordinador sabe qué réplicas tiene cada worker. Un worker que no responde
el inventario queda fuera de esa consulta.

## Tarea
```json
{"tipo": "tarea", "tarea_id": "t-0007", "intento": 1,
 "particion": {"archivo": "maule_2025.csv.gz", "sha256": "…", "bytes": 48211, "filas": 9450, "suma_cantidad": 1234567},
 "consulta": "serie_semanal",
 "filtro": {"categoria": "Respiratoria"}}
```

## Respuesta correcta
```json
{"worker": "nodo1", "tarea_id": "t-0007", "intento": 1, "estado": "ok",
 "parcial": [["Maule", 2025, 1, 1830], ["Maule", 2025, 2, 1795]],
 "filas_leidas": 9450, "suma_particion": 1234567, "segundos_verificacion": 0.03, "segundos_proceso": 0.11}
```

## Respuestas de error
| `estado` | Significado | Qué hace el coordinador |
|---|---|---|
| `particion_invalida` | El SHA-256, las filas o la suma no calzan con el manifiesto | Reasigna a otra réplica y lo registra |
| `particion_ausente` | El worker no tiene ese archivo | Reasigna a otra réplica |
| `solicitud_invalida` | JSON mal formado o faltan campos | Error del coordinador: no reasigna, aborta |

Sin respuesta dentro del timeout (D6) → se reasigna a otra réplica.

## Reglas del coordinador
1. **Una respuesta por tarea:** se acepta la primera respuesta válida de cada `tarea_id`. Las
   que llegan después (p. ej. de un worker que estuvo congelado) se registran y se descartan.
2. **Reasignación:** máximo un intento por réplica disponible. Si ninguna réplica responde, el
   resultado es **INCOMPLETO** y no se informa una suma parcial (igual que en la Guía 2).
3. **Validación del reduce:** con la consulta `total`, la suma de los parciales tiene que ser igual a
   `total_cantidad` del manifiesto.
4. Cada intento queda en el log: tarea, worker, intento, estado y tiempos (sirve para E4).

## Validación de cada respuesta
El coordinador rechaza una respuesta (y da el worker por caído) si el nombre del worker, el
`tarea_id` o el `intento` no calzan, si `filas_leidas` o `suma_particion` difieren del manifiesto,
o si `parcial` está mal formado.

## Planificación
«Pull»: cada worker tiene un hilo en el coordinador que toma la siguiente tarea pendiente de una
partición que ese worker tenga y de la que no haya sido descartado. El worker que termina antes
toma más tareas, así que la carga se equilibra sola.
