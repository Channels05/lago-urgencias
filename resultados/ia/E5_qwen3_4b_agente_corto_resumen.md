# E5 — Asistente con IA local (qwen3:4b, modo agente)

Fecha: 16-12-2026 14:25. 49 preguntas de `ia/preguntas.jsonl`, una corrida, temperatura 0.
Duración total 38.5 min. Memoria del contenedor de Ollama al final: lago-urgencias-ollama-1 3.924GiB / 7.66GiB.

| Métrica | Valor |
|---|---|
| Consulta correcta | 44/49 (90 %) |
| Consulta y parámetros correctos | 45/49 (92 %) |
| Resultado correcto (igual al de la consulta esperada) | 45/49 (92 %) |
| Texto del modelo aceptado por la verificación de cifras | 37/49 |
| Texto reemplazado por plantilla / sin consulta válida | 2/49 / 0/49 |
| Fuera del tema (texto fijo) | 3/49 |
| Sin consultar datos (sobre el proyecto, saludos) | 7/49 |
| Reintento de consulta o corrección de una cifra | 1/49 |
| Consultas por pregunta: mediana (máx) | 1 (1) |
| Referencia independiente (csv.gz) igual al menú | 14/14 |
| Tiempo por pregunta: mediana (mín-máx) | 33.9 s (4.5-167.5) |
| Generación: mediana de tokens/s | 6.7 |

| Consulta esperada | Resultado correcto |
|---|---|
| total | 8/10 |
| peak_semanal | 4/5 |
| ranking_regiones | 5/6 |
| razon_hospitalizacion | 4/4 |
| desfase | 5/5 |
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

- **4.** ¿Cuántas personas se hospitalizaron desde la urgencia en Magallanes durante la pandemia? → esperado `{"consulta": "total", "indicador": "hospitalizaciones_total", "region": "Magallanes", "anio_desde": 2020, "anio_hasta": 2021}`; obtenido `{"consulta": "total", "indicador": "hospitalizaciones_covid", "region": "Magallanes", "region_2": null, "anio_desde": 2020, "anio_hasta": 2021, "n": null, "orden": null}`
- **13.** ¿En qué semana se hospitalizó más gente desde urgencia en Antofagasta? → esperado `{"consulta": "peak_semanal", "indicador": "hospitalizaciones_total", "region": "Antofagasta", "anio_desde": 2025}`; obtenido `{"consulta": "peak_semanal", "indicador": "hospitalizaciones_respiratorias", "region": "Antofagasta", "region_2": null, "anio_desde": 2018, "anio_hasta": 2025, "n": null, "orden": null}`
- **45.** ¿Cuántas consultas por salud mental hubo en Los Lagos en 2022? → esperado `{"consulta": "total", "indicador": "salud_mental", "region": "Los Lagos", "anio_desde": 2022, "anio_hasta": 2022}`; obtenido `{"consulta": "proporcion", "indicador": "salud_mental", "region": "Los Lagos", "region_2": null, "anio_desde": 2022, "anio_hasta": 2022, "n": null, "orden": null}`
- **46.** ¿Qué regiones tuvieron más accidentes de tránsito en 2024? → esperado `{"consulta": "ranking_regiones", "indicador": "accidentes_transito", "anio_desde": 2024, "anio_hasta": 2024, "n": 5, "orden": "mas"}`; obtenido `{"consulta": "comparar_regiones", "indicador": "accidentes_transito", "region": "todas", "region_2": null, "anio_desde": 2024, "anio_hasta": 2024, "n": null, "orden": null}`
