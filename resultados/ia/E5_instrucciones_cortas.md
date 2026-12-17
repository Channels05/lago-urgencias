# E5 — Instrucciones cortas del agente (16-12-2026)

**Por qué:** en CPU la generación se vuelve más lenta cuanto más largo es el contexto. Con una pregunta sola,
qwen3:4b escribe a 11 tokens/s; con las instrucciones completas del agente (unos 2.940 tokens), a 4,5; con la mitad,
a 7,2. *Flash attention* y cambiar los hilos no ayudaron. Además, con el modelo recién cargado, leer las instrucciones
tomaba ~95 s antes de la primera respuesta.

**Cambios** (en `ia/asistente.py`, `ia/consultas_lago.py`, `panel/servidor.py` y `compose.yaml`):

1. Instrucciones de 9.565 a ~5.100 caracteres. La información del proyecto ya no va siempre en las instrucciones: la IA
   la consulta (`sobre_el_proyecto`) solo cuando le preguntan por el proyecto. Descripciones de consultas e indicadores
   más cortas.
2. El JSON de cada paso tiene dos formas (consultar o responder): al responder ya no escribe 9 parámetros vacíos.
3. Regla nueva: «Di solo lo que muestran los resultados: no agregues afirmaciones sobre otras regiones, años o causas, y
   no interpretes más allá de la nota». Una primera versión de la regla no evitó que dijera «se observó en todas las
   regiones» en la pregunta de influenza del guion; esta sí.
4. El aviso del desfase ahora calza con el intervalo de confianza: si la ventaja de esperar es clara, dice que hay una
   anticipación pequeña; si no, que no se distingue de cero. Antes la IA leía «se puede anticipar poco» como «no hay
   anticipación» en Ñuble, donde sí la hay.
5. Ollama deja el modelo siempre cargado (`OLLAMA_KEEP_ALIVE: "-1"`) y el panel lo precalienta al abrirse
   (`precalentar()`, ~50 s, el panel muestra «IA preparándose»).

| | Antes (08-12) | Versión final (16-12) |
|---|---|---|
| Resultado correcto, 49 preguntas de ajuste | 44/49 | 45/49 |
| Resultado correcto, 12 preguntas nuevas | 10/12 | 10/12 |
| Total | 54/61 | 55/61 |
| Tiempo por pregunta, mediana (49) | 66,4 s | 34,8 s |
| Tiempo por pregunta, mediana (12 nuevas) | 62,2 s | 29,5 s |
| Duración de la evaluación completa | 77 min | 42 min |
| Generación, mediana | 4,8 tokens/s | 6,8 tokens/s |

**Preguntas que cambiaron:**

- Mejoraron la 26 (desfase) y la 37 (qué se podría prevenir).
- Empeoró la 21: en Aysén durante la pandemia eligió otra consulta y respondió un 40 % que no corresponde.
- Siguen mal la 4, la 13 y la 46, y las ciudades que no están en las instrucciones (Rancagua y Coyhaique).
- Las preguntas sobre otro país (30 y 108) ahora reciben el texto fijo «fuera del tema»; antes la IA explicaba que el
  lago solo tiene Chile. La de remedios para la gripe (47) y la del nombre de un paciente (29) ahora reciben una
  explicación en vez del texto fijo. En ningún caso se inventa una cifra.

Una evaluación intermedia (`*_corto.*`, con la primera versión de la regla y el aviso antiguo) dio 53/61: los cambios de
instrucciones mueven qué preguntas falla, así que una diferencia de 1 o 2 preguntas no es concluyente. Cada versión se
corrió una vez, con temperatura 0.

Detalle: `E5_qwen3_4b_agente_final.jsonl`, `E5_qwen3_4b_agente_nuevas_final.jsonl` y sus `_resumen.md`.
