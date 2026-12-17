# E5 — Asistente con IA local (qwen3:4b, modo menu)

Fecha: 08-12-2026 01:17. 49 preguntas de `ia/preguntas.jsonl`, una corrida, temperatura 0.
Duración total 27.1 min. Memoria del contenedor de Ollama al final: lago-urgencias-ollama-1 4.144GiB / 7.66GiB.

| Métrica | Valor |
|---|---|
| Consulta correcta | 44/49 (90 %) |
| Consulta y parámetros correctos | 43/49 (88 %) |
| Resultado correcto (igual al de la consulta esperada) | 43/49 (88 %) |
| Texto del modelo aceptado por la verificación de cifras | 37/49 |
| Texto reemplazado por plantilla / sin consulta válida | 1/49 / 2/49 |
| Fuera del tema (texto fijo) | 4/49 |
| Sin consultar datos (sobre el proyecto, saludos) | 5/49 |
| Reintento de consulta o corrección de una cifra | 2/49 |
| Consultas por pregunta: mediana (máx) | 0 (0) |
| Referencia independiente (csv.gz) igual al menú | 14/14 |
| Tiempo por pregunta: mediana (mín-máx) | 33.4 s (18.1-44.6) |
| Generación: mediana de tokens/s | 5.4 |

| Consulta esperada | Resultado correcto |
|---|---|
| total | 9/10 |
| peak_semanal | 5/5 |
| ranking_regiones | 4/6 |
| razon_hospitalizacion | 2/4 |
| desfase | 4/5 |
| fuera_de_alcance | 6/6 |
| sobre_el_proyecto | 5/5 |
| comparar_anios | 1/1 |
| comparar_regiones | 1/1 |
| por_edad | 1/1 |
| por_establecimiento | 1/1 |
| por_mes | 1/1 |
| proporcion | 1/1 |
| plan_invierno | 2/2 |

## Errores

- **4.** ¿Cuántas personas se hospitalizaron desde la urgencia en Magallanes durante la pandemia? → esperado `{"consulta": "total", "indicador": "hospitalizaciones_total", "region": "Magallanes", "anio_desde": 2020, "anio_hasta": 2021}`; obtenido `{"consulta": "comparar_anios", "indicador": "hospitalizaciones_covid", "region": "Magallanes", "region_2": "ninguna", "anio_desde": 2020, "anio_hasta": 2021, "n": 5, "orden": "mas", "tema": null}`
- **16.** ¿Qué región tuvo menos atenciones de urgencia en 2021? → esperado `{"consulta": "ranking_regiones", "indicador": "atenciones_total", "anio_desde": 2021, "anio_hasta": 2021, "n": 1, "orden": "menos"}`; obtenido `{"consulta": "ranking_regiones", "indicador": "atenciones_total", "region": "todas", "region_2": "ninguna", "anio_desde": 2021, "anio_hasta": 2021, "n": 5, "orden": "menos", "tema": null}`
- **17.** Ordena las 4 regiones con menos hospitalizaciones totales desde urgencia en la pandemia → esperado `{"consulta": "ranking_regiones", "indicador": "hospitalizaciones_total", "anio_desde": 2020, "anio_hasta": 2021, "n": 4, "orden": "menos"}`; obtenido `{"consulta": "ranking_regiones", "indicador": "hospitalizaciones_total", "region": "todas", "region_2": "ninguna", "anio_desde": 2018, "anio_hasta": 2025, "n": 4, "orden": "menos", "tema": null}`
- **20.** Tasa de hospitalización respiratoria desde urgencia en Valparaíso entre 2018 y 2025 → esperado `{"consulta": "razon_hospitalizacion", "region": "Valparaíso", "anio_desde": 2018, "anio_hasta": 2025}`; obtenido `{"consulta": "proporcion", "indicador": "hospitalizaciones_respiratorias", "region": "Valparaíso", "region_2": "ninguna", "anio_desde": 2018, "anio_hasta": 2025, "n": 5, "orden": "mas", "tema": null}`
- **21.** ¿Qué proporción de las consultas respiratorias terminó en hospitalización en Aysén durante la pandemia? → esperado `{"consulta": "razon_hospitalizacion", "region": "Aysén", "anio_desde": 2020, "anio_hasta": 2021}`; obtenido `{"consulta": "proporcion", "indicador": "hospitalizaciones_respiratorias", "region": "Aysén", "region_2": "ninguna", "anio_desde": 2020, "anio_hasta": 2021, "n": 5, "orden": "mas", "tema": null}`
- **26.** Correlación con desfase entre atenciones y hospitalizaciones respiratorias en Atacama antes de la pandemia → esperado `{"consulta": "desfase", "region": "Atacama", "anio_desde": 2018, "anio_hasta": 2019}`; obtenido `{"consulta": "desfase", "indicador": null, "region": "Atacama", "region_2": "ninguna", "anio_desde": 2018, "anio_hasta": 2025, "n": 5, "orden": "mas", "tema": null}`
