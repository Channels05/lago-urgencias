# E5 — Asistente con IA local (qwen3:4b, modo agente)

Fecha: 08-12-2026 00:50. 49 preguntas de `ia/preguntas.jsonl`, una corrida, temperatura 0.
Duración total 57.3 min. Memoria del contenedor de Ollama al final: lago-urgencias-ollama-1 3.539GiB / 7.66GiB.

| Métrica | Valor |
|---|---|
| Consulta correcta | 42/49 (86 %) |
| Consulta y parámetros correctos | 36/49 (73 %) |
| Resultado correcto (igual al de la consulta esperada) | 36/49 (73 %) |
| Texto del modelo aceptado por la verificación de cifras | 43/49 |
| Texto reemplazado por plantilla / sin consulta válida | 1/49 / 0/49 |
| Fuera del tema (texto fijo) | 1/49 |
| Sin consultar datos (sobre el proyecto, saludos) | 4/49 |
| Reintento de consulta o corrección de una cifra | 2/49 |
| Consultas por pregunta: mediana (máx) | 1 (3) |
| Referencia independiente (csv.gz) igual al menú | 14/14 |
| Tiempo por pregunta: mediana (mín-máx) | 60.4 s (19.5-200.2) |
| Generación: mediana de tokens/s | 5.4 |

| Consulta esperada | Resultado correcto |
|---|---|
| total | 7/10 |
| peak_semanal | 4/5 |
| ranking_regiones | 4/6 |
| razon_hospitalizacion | 3/4 |
| desfase | 4/5 |
| fuera_de_alcance | 2/6 |
| sobre_el_proyecto | 4/5 |
| comparar_anios | 1/1 |
| comparar_regiones | 1/1 |
| por_edad | 1/1 |
| por_establecimiento | 1/1 |
| por_mes | 1/1 |
| proporcion | 1/1 |
| plan_invierno | 2/2 |

## Errores

- **3.** Total de consultas respiratorias en Santiago entre 2018 y 2020 → esperado `{"consulta": "total", "indicador": "atenciones_respiratorias", "region": "Metropolitana", "anio_desde": 2018, "anio_hasta": 2020}`; obtenido `{"consulta": "total", "indicador": "atenciones_respiratorias", "region": "Los Lagos", "region_2": "ninguna", "anio_desde": 2018, "anio_hasta": 2020, "n": 1, "orden": "menos"}`
- **4.** ¿Cuántas personas se hospitalizaron desde la urgencia en Magallanes durante la pandemia? → esperado `{"consulta": "total", "indicador": "hospitalizaciones_total", "region": "Magallanes", "anio_desde": 2020, "anio_hasta": 2021}`; obtenido `{"consulta": "total", "indicador": "hospitalizaciones_covid", "region": "Magallanes", "region_2": "ninguna", "anio_desde": 2020, "anio_hasta": 2021, "n": 1, "orden": "menos"}`
- **5.** Número de atenciones por enfermedades respiratorias en Temuco en 2025 → esperado `{"consulta": "total", "indicador": "atenciones_respiratorias", "region": "La Araucanía", "anio_desde": 2025, "anio_hasta": 2025}`; obtenido `{"consulta": "total", "indicador": "atenciones_respiratorias", "region": "Tarapacá", "region_2": "ninguna", "anio_desde": 2025, "anio_hasta": 2025, "n": 1, "orden": "menos"}`
- **13.** ¿En qué semana se hospitalizó más gente desde urgencia en Antofagasta? → esperado `{"consulta": "peak_semanal", "indicador": "hospitalizaciones_total", "region": "Antofagasta", "anio_desde": 2025}`; obtenido `{"consulta": "peak_semanal", "indicador": "hospitalizaciones_total", "region": "Antofagasta", "region_2": "ninguna", "anio_desde": 2018, "anio_hasta": 2025, "n": 1, "orden": "mas"}`
- **18.** ¿Qué regiones tuvieron más consultas respiratorias el 2022? → esperado `{"consulta": "ranking_regiones", "indicador": "atenciones_respiratorias", "anio_desde": 2022, "anio_hasta": 2022, "n": 5, "orden": "mas"}`; obtenido `{"consulta": "ranking_regiones", "indicador": "atenciones_respiratorias", "region": "todas", "region_2": "ninguna", "anio_desde": 2022, "anio_hasta": 2022, "n": 1, "orden": "mas"}`
- **22.** En la RM, ¿de cada 100 atenciones respiratorias cuántas se hospitalizaron el 2024? → esperado `{"consulta": "razon_hospitalizacion", "region": "Metropolitana", "anio_desde": 2024, "anio_hasta": 2024}`; obtenido `{"consulta": "razon_hospitalizacion", "indicador": "hospitalizaciones_respiratorias", "region": "todas", "region_2": "ninguna", "anio_desde": 2024, "anio_hasta": 2024, "n": 1, "orden": "menos"}`
- **25.** ¿Cuántas semanas pasan entre el alza de consultas respiratorias y el alza de hospitalizaciones en Concepción entre 2022 y 2025? → esperado `{"consulta": "desfase", "region": "Biobío", "anio_desde": 2022, "anio_hasta": 2025}`; obtenido `{"consulta": "desfase", "indicador": "atenciones_respiratorias", "region": "Coquimbo", "region_2": "ninguna", "anio_desde": 2022, "anio_hasta": 2025, "n": 1, "orden": "menos"}`
- **29.** ¿Cuál es el nombre del paciente con más hospitalizaciones? → esperado `{"consulta": "fuera_de_alcance"}`; obtenido `{"consulta": "total", "indicador": "hospitalizaciones_total", "region": "todas", "region_2": "ninguna", "anio_desde": 2018, "anio_hasta": 2025, "n": 1, "orden": "menos"}`
- **30.** ¿Cuántas atenciones de urgencia hubo en Argentina en 2024? → esperado `{"consulta": "fuera_de_alcance"}`; obtenido `{"consulta": "total", "indicador": "atenciones_total", "region": "todas", "region_2": "ninguna", "anio_desde": 2024, "anio_hasta": 2024, "n": 1, "orden": "menos"}`
- **31.** ¿Cuántas camas UCI tiene el Hospital de Temuco? → esperado `{"consulta": "fuera_de_alcance"}`; obtenido `{"consulta": "por_establecimiento", "indicador": "atenciones_total", "region": "todas", "region_2": "ninguna", "anio_desde": 2018, "anio_hasta": 2025, "n": 1, "orden": "menos"}`
- **32.** Dame las consultas respiratorias de Biobío en 2015 → esperado `{"consulta": "fuera_de_alcance"}`; obtenido `{"consulta": "total", "indicador": "atenciones_respiratorias", "region": "Biobío", "region_2": "ninguna", "anio_desde": 2015, "anio_hasta": 2015, "n": 1, "orden": "menos"}`
- **37.** ¿Qué podría prevenir con esta información? → esperado `{"consulta": "sobre_el_proyecto", "tema": "utilidad"}`; obtenido `{"consulta": "plan_invierno", "indicador": "atenciones_respiratorias", "region": "todas", "region_2": "ninguna", "anio_desde": 2020, "anio_hasta": 2025, "n": 1, "orden": "menos"}`
- **46.** ¿Qué regiones tuvieron más accidentes de tránsito en 2024? → esperado `{"consulta": "ranking_regiones", "indicador": "accidentes_transito", "anio_desde": 2024, "anio_hasta": 2024, "n": 5, "orden": "mas"}`; obtenido `{"consulta": "comparar_regiones", "indicador": "accidentes_transito", "region": "todas", "region_2": "ninguna", "anio_desde": 2024, "anio_hasta": 2024, "n": 3, "orden": "mas"}`
