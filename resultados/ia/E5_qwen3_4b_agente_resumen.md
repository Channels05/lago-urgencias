# E5 — Asistente con IA local (qwen3:4b, modo agente)

Fecha: 08-12-2026 15:16. 49 preguntas de `ia/preguntas.jsonl`, una corrida, temperatura 0.
Duración total 64.5 min. Memoria del contenedor de Ollama al final: lago-urgencias-ollama-1 4.001GiB / 7.66GiB.

| Métrica | Valor |
|---|---|
| Consulta correcta | 43/49 (88 %) |
| Consulta y parámetros correctos | 44/49 (90 %) |
| Resultado correcto (igual al de la consulta esperada) | 44/49 (90 %) |
| Texto del modelo aceptado por la verificación de cifras | 40/49 |
| Texto reemplazado por plantilla / sin consulta válida | 1/49 / 0/49 |
| Fuera del tema (texto fijo) | 2/49 |
| Sin consultar datos (sobre el proyecto, saludos) | 6/49 |
| Reintento de consulta o corrección de una cifra | 1/49 |
| Consultas por pregunta: mediana (máx) | 1 (3) |
| Referencia independiente (csv.gz) igual al menú | 14/14 |
| Tiempo por pregunta: mediana (mín-máx) | 66.4 s (22.1-328.0) |
| Generación: mediana de tokens/s | 4.8 |

| Consulta esperada | Resultado correcto |
|---|---|
| total | 9/10 |
| peak_semanal | 4/5 |
| ranking_regiones | 5/6 |
| razon_hospitalizacion | 4/4 |
| desfase | 4/5 |
| fuera_de_alcance | 6/6 |
| sobre_el_proyecto | 4/5 |
| comparar_anios | 1/1 |
| comparar_regiones | 1/1 |
| por_edad | 1/1 |
| por_establecimiento | 1/1 |
| por_mes | 1/1 |
| proporcion | 1/1 |
| plan_invierno | 2/2 |

## Errores

- **4.** ¿Cuántas personas se hospitalizaron desde la urgencia en Magallanes durante la pandemia? → esperado `{"consulta": "total", "indicador": "hospitalizaciones_total", "region": "Magallanes", "anio_desde": 2020, "anio_hasta": 2021}`; obtenido `{"consulta": "total", "indicador": "hospitalizaciones_covid", "region": "Magallanes", "region_2": "ninguna", "anio_desde": 2020, "anio_hasta": 2021, "n": 1, "orden": "mas"}`
- **13.** ¿En qué semana se hospitalizó más gente desde urgencia en Antofagasta? → esperado `{"consulta": "peak_semanal", "indicador": "hospitalizaciones_total", "region": "Antofagasta", "anio_desde": 2025}`; obtenido `{"consulta": "peak_semanal", "indicador": "hospitalizaciones_total", "region": "Antofagasta", "region_2": "ninguna", "anio_desde": 2018, "anio_hasta": 2025, "n": 1, "orden": "mas"}`
- **26.** Correlación con desfase entre atenciones y hospitalizaciones respiratorias en Atacama antes de la pandemia → esperado `{"consulta": "desfase", "region": "Atacama", "anio_desde": 2018, "anio_hasta": 2019}`; obtenido `{"consulta": "desfase", "indicador": "atenciones_respiratorias", "region": "Atacama", "region_2": "ninguna", "anio_desde": 2018, "anio_hasta": 2021, "n": 1, "orden": "menos"}`
- **37.** ¿Qué podría prevenir con esta información? → esperado `{"consulta": "sobre_el_proyecto", "tema": "utilidad"}`; obtenido `{"consulta": "plan_invierno", "indicador": "atenciones_respiratorias", "region": "todas", "region_2": "ninguna", "anio_desde": 2018, "anio_hasta": 2025, "n": 1, "orden": "mas"}`
- **46.** ¿Qué regiones tuvieron más accidentes de tránsito en 2024? → esperado `{"consulta": "ranking_regiones", "indicador": "accidentes_transito", "anio_desde": 2024, "anio_hasta": 2024, "n": 5, "orden": "mas"}`; obtenido `{"consulta": "comparar_regiones", "indicador": "accidentes_transito", "region": "todas", "region_2": "ninguna", "anio_desde": 2024, "anio_hasta": 2024, "n": 5, "orden": "mas"}`
