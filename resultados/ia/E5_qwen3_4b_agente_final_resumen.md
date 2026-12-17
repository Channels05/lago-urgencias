# E5 — Asistente con IA local (qwen3:4b, modo agente)

Fecha: 16-12-2026 15:15. 49 preguntas de `ia/preguntas.jsonl`, una corrida, temperatura 0.
Duración total 35.2 min. Memoria del contenedor de Ollama al final: lago-urgencias-ollama-1 4.15GiB / 7.66GiB.

| Métrica | Valor |
|---|---|
| Consulta correcta | 42/49 (86 %) |
| Consulta y parámetros correctos | 45/49 (92 %) |
| Resultado correcto (igual al de la consulta esperada) | 45/49 (92 %) |
| Texto del modelo aceptado por la verificación de cifras | 37/49 |
| Texto reemplazado por plantilla / sin consulta válida | 2/49 / 0/49 |
| Fuera del tema (texto fijo) | 1/49 |
| Sin consultar datos (sobre el proyecto, saludos) | 9/49 |
| Reintento de consulta o corrección de una cifra | 0/49 |
| Consultas por pregunta: mediana (máx) | 1 (1) |
| Referencia independiente (csv.gz) igual al menú | 14/14 |
| Tiempo por pregunta: mediana (mín-máx) | 34.8 s (5.3-129.8) |
| Generación: mediana de tokens/s | 6.8 |

| Consulta esperada | Resultado correcto |
|---|---|
| total | 9/10 |
| peak_semanal | 4/5 |
| ranking_regiones | 5/6 |
| razon_hospitalizacion | 3/4 |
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
- **21.** ¿Qué proporción de las consultas respiratorias terminó en hospitalización en Aysén durante la pandemia? → esperado `{"consulta": "razon_hospitalizacion", "region": "Aysén", "anio_desde": 2020, "anio_hasta": 2021}`; obtenido `{"consulta": "proporcion", "indicador": "hospitalizaciones_respiratorias", "region": "Aysén", "region_2": null, "anio_desde": 2020, "anio_hasta": 2021, "n": null, "orden": null}`
- **46.** ¿Qué regiones tuvieron más accidentes de tránsito en 2024? → esperado `{"consulta": "ranking_regiones", "indicador": "accidentes_transito", "anio_desde": 2024, "anio_hasta": 2024, "n": 5, "orden": "mas"}`; obtenido `{"consulta": "comparar_regiones", "indicador": "accidentes_transito", "region": "todas", "region_2": null, "anio_desde": 2024, "anio_hasta": 2024, "n": null, "orden": null}`
