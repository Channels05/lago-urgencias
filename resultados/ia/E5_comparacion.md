# E5 — Modo agente contra modo menú (qwen3:4b)

Fecha: 08-12-2026. Una corrida por fila, temperatura 0, en el notebook del proyecto (i5-1135G7, sin GPU útil).

**Modo menú (el anterior):**
- La IA elige una sola consulta de una lista cerrada y redacta la respuesta en un segundo paso.
- Los saludos, las preguntas sobre el proyecto y las que quedan fuera del tema reciben textos fijos.

**Modo agente (el actual):**
- La IA decide si consulta o no, y puede hacer hasta 3 consultas.
- Ella misma escribe todas las respuestas.
- El programa ejecuta las consultas y verifica cada número. Solo el rechazo por tema es un texto fijo.

| Corrida | Preguntas | Resultado correcto | Mediana por pregunta | Archivo |
|---|---|---|---|---|
| Menú | 49 de `preguntas.jsonl` | 43/49 (88 %) | 33,4 s | `E5_qwen3_4b_menu_resumen.md` |
| Agente v1 (primeras instrucciones) | 49 de `preguntas.jsonl` | 36/49 (73 %) | 60,4 s | `E5_qwen3_4b_agente_v1_resumen.md` |
| Agente v2 (instrucciones mejoradas) | 49 de `preguntas.jsonl` | 44/49 (90 %) | 66,4 s | `E5_qwen3_4b_agente_resumen.md` |
| **Agente v2, preguntas nuevas** | 12 de `preguntas_nuevas.jsonl` | **10/12 (83 %)** | 62,2 s | `E5_qwen3_4b_agente_nuevas_resumen.md` |
| **Menú, preguntas nuevas** | 12 de `preguntas_nuevas.jsonl` | **8/12 (67 %)** | 30,2 s | `E5_qwen3_4b_menu_nuevas_resumen.md` |

## Qué cambió entre v1 y v2

Los fallos de v1 se corrigieron mejorando las instrucciones del agente, sin reglas ni textos armados en el código:
- **Ciudades:** se agregó a qué región pertenece cada ciudad (Santiago, Concepción, Temuco, Chillán, etc.), que el modo menú ya tenía. En v1, la consulta de «Santiago» se hizo sobre Los Lagos y la de «Concepción» sobre Coquimbo, y la respuesta igual nombraba la ciudad pedida.
- **Lo que el lago no tiene:** otro país, años fuera de 2018-2025, datos de pacientes o de un hospital. En v1, a «¿cuántas urgencias hubo en Argentina?» respondía con el total de Chile.
- **Rankings:** «qué regiones» (plural) va con 5 regiones y «qué región» con 1.
- **Ejemplos:** se agregaron ejemplos de cada caso.

## Cómo leer estos números

- **El 90 % de v2 es optimista.** Las instrucciones se mejoraron mirando los fallos de esas mismas 49 preguntas.
- **La medida honesta son las 12 preguntas nuevas.** No se usaron para ajustar nada, y ahí el agente acierta 10/12 y el menú 8/12. Con 12 preguntas, la diferencia es indicativa, no concluyente.
- **El agente tarda el doble que el menú** (unos 60 s contra unos 30 s), porque hace dos pasos con el modelo como mínimo.

## Fallos que quedan (agente v2)

- **Ciudades que no están en las instrucciones.** El modelo de 4B no sabe bien la geografía de Chile:
  - Rancagua la tomó como Ñuble y Coyhaique como Coquimbo.
  - El agente al menos dice qué región usó («Coyhaique (Coquimbo)»).
  - El menú se equivoca más y lo calla: presentó la cifra de La Araucanía como si fuera de La Serena (102) y la de Coquimbo como si fuera de Copiapó (103).
- **Pregunta 4.** «Cuántas personas se hospitalizaron durante la pandemia» la toma como hospitalizaciones por covid. La regla «la pandemia es un período, no una causa» no bastó.
- **Pregunta 13.** El peak semanal sin año lo busca en todo 2018-2025. Esa lectura es razonable, pero se esperaba 2025.
- **Pregunta 37.** «¿Qué podría prevenir con esta información?»:
  - Se esperaba una respuesta sobre el proyecto; el agente consultó `plan_invierno`.
  - Lo que propuso estaba bien encaminado, pero su texto tenía una cifra que no calzaba con el resultado, así que se mostraron las cifras del lago.
  - Tardó 328 s.
- **Formato.** A veces escribe los miles con coma (4,172,930) en vez de punto. La cifra es correcta.

## Ajustes hechos después de la corrida v2

Se probaron solo en las preguntas 16, 18, 26 y 46, con 4/4 correctas; no hay una corrida completa nueva.

- **«Antes de la pandemia» = 2018-2019 (pregunta 26).** La regla estaba en el modo menú, pero faltaba en el agente.
- **Error de `comparar_regiones` (pregunta 46).** Cuando falta la segunda región, el error ahora sugiere `ranking_regiones`.
  - En v2 el agente probó 3 veces y terminó diciendo que no había datos de 2024, algo falso.
  - La verificación no lo detecta porque es una frase sin cifras.

## Dato a tener presente

En accidentes de tránsito, La Araucanía tiene cerca de 9 veces más atenciones que cualquier otra región todos los años: 83.218 en 2022, 92.862 en 2023 y 98.888 en 2024, contra unas 10.000 de la segunda. La cifra viene así del lago, no es un error del asistente. Probablemente es una diferencia en cómo esa región registra la causa en el DEIS; falta revisarlo.
