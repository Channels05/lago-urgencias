# Declaración de uso de IA

Se usó Claude (Anthropic) como asistente, con el mismo reparto que en la Guía 2.

| Parte | Quién |
|---|---|
| Estructura del repositorio, plan de trabajo y propuestas iniciales de `DECISIONES.md` | Claude (24-nov-2026) |
| `herramientas/particionar.py`, `motor/particiones.py` | Claude (24-nov-2026) |
| Scripts del clúster | Reutilizados de la Guía 2, con un parámetro nuevo (`-CarpetaDiscos`) |
| `motor/consultas.py`, `motor/worker.py`, `motor/coordinator.py` (reparto y reasignación), `herramientas/distribuir.py`, `pruebas/probar_local.py`, `cluster/ejecutar_cluster.py` | Claude (24-nov-2026) |
| Scripts de E1, E2 y E4, `herramientas/analizar_experimentos.py` y los gráficos; medición del 24-nov-2026 | Claude (24-nov-2026) |
| `herramientas/a_parquet.py`, `herramientas/lago.py`, `compose.yaml` y `env.example` (lago en MinIO) | Claude (07-dic-2026) |
| `ia/` (asistente con IA local, menú de consultas, preguntas de prueba y evaluador E5) y el servicio `ollama` de `compose.yaml` | Claude (07-dic-2026), a pedido de Felipe |
| Etapa 2: modo MinIO del worker y del coordinador, `lago.py urls`, `herramientas/referencia.py`, `pruebas/probar_minio_local.py`, cambios en `cluster/ejecutar_cluster.py`; E3 (`experimentos/E3_motores/`, `spark/Dockerfile`) y sus corridas | Claude (07-dic-2026) |
| Panel web `panel/` (servidor FastAPI y página con gráficos SVG), pedido por Felipe para la demo | Claude (07-dic-2026) |
| Instrucciones del asistente acortadas a la mitad, precalentamiento en el panel y repetición del E5 (`resultados/ia/E5_instrucciones_cortas.md`), a pedido de Felipe para que responda más rápido | Claude (16-dic-2026) |
| Discurso de la presentación (queda en el equipo de Felipe, fuera del repositorio) y presentación de 6 diapositivas (`docs/presentacion_final.pptx`, generada con `herramientas/generar_presentacion.js`), a pedido de Felipe | Claude (16 y 17-dic-2026); la presentación oral es de Felipe |
| Ampliación del asistente: 22 indicadores y las consultas `comparar_anios`, `comparar_regiones`, `por_edad`, `por_establecimiento`, `por_mes`, `proporcion` y `plan_invierno`; límites de tema y saludos; modo agente del asistente | Claude (07-dic-2026), a pedido de Felipe |
| `herramientas/consulta_duckdb.py` y guion de la demo (`docs/demo_avance.md`), ensayado el 07-dic-2026, y guion final (`docs/demo_final.md`), ensayado el 14-dic-2026 | Claude; la presentación oral es de Felipe |
| Análisis de desfase (`herramientas/analizar_desfase.py`, `graficar_desfase.py`, `resultados/salud/`), avisos del asistente y borrador de las secciones técnicas del informe (2 a 11) | Claude (14-dic-2026) |
| E3 definitivo: `medir_definitivo.py`, `speedup.py`, ejecución de la serie y su resumen en el informe | Claude (14-dic-2026) |
| Elección del período, volumen, formato, réplica, granularidad y parámetros (`DECISIONES.md`) | Felipe. El «Por qué» de D1 sale de sus respuestas, redactado con ayuda de Claude. Los de D2 a D12 los redactó Claude (14-dic-2026), a pedido de Felipe; las marcas de borrador se quitaron el 17-dic-2026 a pedido de Felipe |
| Partes de análisis del informe: resumen, por qué el clúster es más lento que DuckDB, elección del timeout, lectura del resultado de salud y conclusiones | Redactadas por Claude (16-dic-2026), a pedido de Felipe, con las cifras de las mediciones; las marcas de borrador se quitaron el 17-dic-2026 a pedido de Felipe |
| Informe, 17-dic-2026: párrafo de resultados de la IA (E5) en la sección 8, enlace al repositorio y referencias completas (URLs, años, informe técnico de Qwen3) | Redactado por Claude, a pedido de Felipe |
| Revisión final del informe y de las decisiones; presentación oral | Felipe |

Actualizar esta tabla con cada parte nueva (worker, coordinador, experimentos, gráficos).
