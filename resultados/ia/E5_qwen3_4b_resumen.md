# E5 — Asistente con IA local (qwen3:4b)

Fecha: 07-12-2026 18:40. 32 preguntas de `ia/preguntas.jsonl`, una corrida, temperatura 0.
Duración total 12.7 min. Memoria del contenedor de Ollama al final: lago-urgencias-ollama-1 3.571GiB / 7.66GiB.

| Métrica | Valor |
|---|---|
| Consulta correcta | 31/32 (97 %) |
| Consulta y parámetros correctos | 29/32 (91 %) |
| Resultado correcto (igual al de la consulta esperada) | 29/32 (91 %) |
| Texto del modelo aceptado por la verificación de cifras | 27/32 |
| Texto reemplazado por plantilla / sin consulta válida | 4/32 / 1/32 |
| Preguntas que necesitaron reintento | 1/32 |
| Referencia independiente (csv.gz) igual al menú | 12/12 |
| Tiempo por pregunta: mediana (mín-máx) | 22.2 s (11.3-33.3) |
| Generación: mediana de tokens/s | 9.3 |

| Consulta esperada | Resultado correcto |
|---|---|
| total | 7/8 |
| peak_semanal | 4/5 |
| ranking_regiones | 4/5 |
| razon_hospitalizacion | 4/4 |
| desfase | 5/5 |
| fuera_de_alcance | 5/5 |

## Errores

- **4.** ¿Cuántas personas se hospitalizaron desde la urgencia en Magallanes durante la pandemia? → esperado `{"consulta": "total", "indicador": "hospitalizaciones_total", "region": "Magallanes", "anio_desde": 2020, "anio_hasta": 2021}`; obtenido `{"consulta": "total", "indicador": "hospitalizaciones_respiratorias", "region": "Magallanes", "anio_desde": 2020, "anio_hasta": 2021, "n": 5, "orden": "mas"}`
- **13.** ¿En qué semana se hospitalizó más gente desde urgencia en Antofagasta? → esperado `{"consulta": "peak_semanal", "indicador": "hospitalizaciones_total", "region": "Antofagasta", "anio_desde": 2025}`; obtenido `{"consulta": "peak_semanal", "indicador": "hospitalizaciones_respiratorias", "region": "Antofagasta", "anio_desde": 2025, "anio_hasta": 2025, "n": 5, "orden": "mas"}`
- **16.** ¿Qué región tuvo menos atenciones de urgencia en 2021? → esperado `{"consulta": "ranking_regiones", "indicador": "atenciones_total", "anio_desde": 2021, "anio_hasta": 2021, "n": 1, "orden": "menos"}`; obtenido `{"consulta": "ranking_regiones", "indicador": "atenciones_total", "region": "todas", "anio_desde": 2021, "anio_hasta": 2021, "n": 5, "orden": "menos"}`

## Corrección posterior del verificador (07-dic-2026)

Los 4 textos reemplazados (preguntas 22, 29, 30 y 31) eran falsas alarmas: el modelo citó el rango 2018-2025 (viene de
las instrucciones) o el año de la pregunta, que no estaban en el resultado. Se corrigió `verificar_numeros` para aceptar
esos números y se volvieron a revisar los mismos textos sin llamar al modelo: los 4 pasan. Con el verificador corregido,
31/32 textos del modelo se aceptan; el restante es la pregunta 32 (año 2015), que no tiene consulta válida. Una cifra
inventada (12.608 en vez de 12.607) se sigue detectando.

## Lectura

- Los 3 errores son de interpretación, no de datos: en 4 y 13 «se hospitalizaron» (sin decir respiratorio) se tomó como
  hospitalizaciones respiratorias, y la respuesta lo dice explícitamente; en 16 pidió «qué región» y el modelo trajo 5
  (la primera es la correcta, pero la métrica es estricta).
- No se ajustaron las instrucciones del modelo con estas mismas 32 preguntas: si se mejoran, hay que medir con
  preguntas nuevas para no sobreajustar.
- El menú de consultas coincide 12/12 con la referencia independiente leída de los .csv.gz.
