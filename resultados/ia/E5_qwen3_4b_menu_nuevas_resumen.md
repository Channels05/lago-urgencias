# E5 — Asistente con IA local (qwen3:4b, modo menu)

Fecha: 08-12-2026 15:37. 12 preguntas de `ia/preguntas_nuevas.jsonl`, una corrida, temperatura 0.
Duración total 7.9 min. Memoria del contenedor de Ollama al final: lago-urgencias-ollama-1 4.785GiB / 7.66GiB.

| Métrica | Valor |
|---|---|
| Consulta correcta | 11/12 (92 %) |
| Consulta y parámetros correctos | 8/12 (67 %) |
| Resultado correcto (igual al de la consulta esperada) | 8/12 (67 %) |
| Texto del modelo aceptado por la verificación de cifras | 9/12 |
| Texto reemplazado por plantilla / sin consulta válida | 0/12 / 1/12 |
| Fuera del tema (texto fijo) | 2/12 |
| Sin consultar datos (sobre el proyecto, saludos) | 0/12 |
| Reintento de consulta o corrección de una cifra | 1/12 |
| Consultas por pregunta: mediana (máx) | 0 (0) |
| Referencia independiente (csv.gz) igual al menú | 5/5 |
| Tiempo por pregunta: mediana (mín-máx) | 30.2 s (17.9-41.9) |
| Generación: mediana de tokens/s | 5.8 |

| Consulta esperada | Resultado correcto |
|---|---|
| total | 1/4 |
| ranking_regiones | 2/2 |
| peak_semanal | 1/1 |
| razon_hospitalizacion | 0/1 |
| fuera_de_alcance | 3/3 |
| comparar_anios | 1/1 |

## Errores

- **101.** ¿Cuántas consultas respiratorias hubo en Rancagua en 2023? → esperado `{"consulta": "total", "indicador": "atenciones_respiratorias", "region": "O'Higgins", "anio_desde": 2023, "anio_hasta": 2023}`; obtenido `{"consulta": "total", "indicador": "atenciones_respiratorias", "region": "Magallanes", "region_2": "ninguna", "anio_desde": 2023, "anio_hasta": 2023, "n": 5, "orden": "mas", "tema": null}`
- **102.** Hospitalizaciones totales desde urgencia en La Serena durante 2021 → esperado `{"consulta": "total", "indicador": "hospitalizaciones_total", "region": "Coquimbo", "anio_desde": 2021, "anio_hasta": 2021}`; obtenido `{"consulta": "total", "indicador": "hospitalizaciones_total", "region": "La Araucanía", "region_2": "ninguna", "anio_desde": 2021, "anio_hasta": 2021, "n": 5, "orden": "mas", "tema": null}`
- **103.** ¿Cuántas atenciones por neumonía hubo en Copiapó entre 2022 y 2024? → esperado `{"consulta": "total", "indicador": "neumonia", "region": "Atacama", "anio_desde": 2022, "anio_hasta": 2024}`; obtenido `{"consulta": "total", "indicador": "neumonia", "region": "Coquimbo", "region_2": "ninguna", "anio_desde": 2022, "anio_hasta": 2024, "n": 5, "orden": "mas", "tema": null}`
- **107.** ¿Cuántas hospitalizaciones respiratorias hubo por cada 100 consultas respiratorias en Coyhaique en 2019? → esperado `{"consulta": "razon_hospitalizacion", "region": "Aysén", "anio_desde": 2019, "anio_hasta": 2019}`; obtenido `{"consulta": "razon_hospitalizacion", "indicador": null, "region": "Coquimbo", "region_2": "ninguna", "anio_desde": 2019, "anio_hasta": 2019, "n": 5, "orden": "mas", "tema": null}`
