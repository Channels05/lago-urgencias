# E5 — Asistente con IA local (qwen3:4b, modo agente)

Fecha: 16-12-2026 14:32. 12 preguntas de `ia/preguntas_nuevas.jsonl`, una corrida, temperatura 0.
Duración total 6.9 min. Memoria del contenedor de Ollama al final: lago-urgencias-ollama-1 3.924GiB / 7.66GiB.

| Métrica | Valor |
|---|---|
| Consulta correcta | 10/12 (83 %) |
| Consulta y parámetros correctos | 8/12 (67 %) |
| Resultado correcto (igual al de la consulta esperada) | 8/12 (67 %) |
| Texto del modelo aceptado por la verificación de cifras | 8/12 |
| Texto reemplazado por plantilla / sin consulta válida | 1/12 / 0/12 |
| Fuera del tema (texto fijo) | 1/12 |
| Sin consultar datos (sobre el proyecto, saludos) | 2/12 |
| Reintento de consulta o corrección de una cifra | 0/12 |
| Consultas por pregunta: mediana (máx) | 1 (1) |
| Referencia independiente (csv.gz) igual al menú | 5/5 |
| Tiempo por pregunta: mediana (mín-máx) | 30.1 s (4.9-54.9) |
| Generación: mediana de tokens/s | 6.9 |

| Consulta esperada | Resultado correcto |
|---|---|
| total | 2/4 |
| ranking_regiones | 2/2 |
| peak_semanal | 0/1 |
| razon_hospitalizacion | 0/1 |
| fuera_de_alcance | 3/3 |
| comparar_anios | 1/1 |

## Errores

- **101.** ¿Cuántas consultas respiratorias hubo en Rancagua en 2023? → esperado `{"consulta": "total", "indicador": "atenciones_respiratorias", "region": "O'Higgins", "anio_desde": 2023, "anio_hasta": 2023}`; obtenido `{"consulta": "total", "indicador": "atenciones_respiratorias", "region": "Los Ríos", "region_2": null, "anio_desde": 2023, "anio_hasta": 2023, "n": null, "orden": null}`
- **103.** ¿Cuántas atenciones por neumonía hubo en Copiapó entre 2022 y 2024? → esperado `{"consulta": "total", "indicador": "neumonia", "region": "Atacama", "anio_desde": 2022, "anio_hasta": 2024}`; obtenido `{"consulta": "total", "indicador": "atenciones_respiratorias", "region": "Atacama", "region_2": null, "anio_desde": 2022, "anio_hasta": 2024, "n": null, "orden": null}`
- **106.** ¿Qué semana de 2023 tuvo más consultas respiratorias en el Maule? → esperado `{"consulta": "peak_semanal", "indicador": "atenciones_respiratorias", "region": "Maule", "anio_desde": 2023}`; obtenido `{"consulta": "peak_semanal", "indicador": "atenciones_respiratorias", "region": "Ñuble", "region_2": null, "anio_desde": 2023, "anio_hasta": 2023, "n": null, "orden": null}`
- **107.** ¿Cuántas hospitalizaciones respiratorias hubo por cada 100 consultas respiratorias en Coyhaique en 2019? → esperado `{"consulta": "razon_hospitalizacion", "region": "Aysén", "anio_desde": 2019, "anio_hasta": 2019}`; obtenido `{"consulta": "razon_hospitalizacion", "indicador": "hospitalizaciones_respiratorias", "region": "Coquimbo", "region_2": null, "anio_desde": 2019, "anio_hasta": 2019, "n": null, "orden": null}`
