# Plan de trabajo

Sin enunciado oficial todavía (24-nov-2026). Cuando llegue, revisar la fase 0 y
ajustar el resto. Las duraciones son estimaciones en días de trabajo.

**Reparto (igual que en la Guía 2):** Claude monta la infraestructura, los scripts
de medición y los gráficos. Felipe elige casos y parámetros (`DECISIONES.md`) y
escribe el análisis y las conclusiones. Todo queda en `DECLARACION_IA.md`.

---

## Fase 0 — Preparación (1 día) ⚠ bloquea todo lo demás
- [ ] Conseguir el enunciado: fecha, modalidad (individual o grupal), entregables
      (¿informe, presentación, demo en vivo?), rúbrica y tecnologías exigidas.
      Si exige Spark, Kafka, Kubernetes o nube, adaptar el plan antes de seguir.
- [x] **Espacio (26-nov-2026):** D tiene 223 GB libres; ya caben las bases crudas del DEIS, un nodo3 y
      repeticiones extra. C sigue con 3,6 GB: los discos de las VM de la Guía 2 están en C y crecen al
      escribir. Si se agrega un nodo3 o se cargan datos grandes en las VM, crear los discos nuevos en D
      (`iniciar_cluster.ps1 -CarpetaDiscos`).
- [x] Mover el proyecto a `D:\TRABAJO-3-INFRAESTRUCTURA\proyecto-final` (24-nov-2026).
- [x] Crear el repositorio en GitHub y hacer el primer commit (17-dic-2026: https://github.com/Channels05/lago-urgencias, público).
- [x] ~~Descargar el DEIS por partes~~: con 223 GB libres en D ya no hace falta (26-nov-2026).
- [x] Revisar que el clúster de la Guía 2 sigue arrancando (sí; se usó en todas las mediciones): `.\cluster\iniciar_cluster.ps1 -SinVentana`.
- [ ] Cruzar fechas con el proyecto de Visualización de datos (entrega 2-dic-2026), que usa los mismos datos.

## Fase 1 — Datos (2 días)
- [x] Herramienta de particionado con manifiesto y verificación (`herramientas/particionar.py`, 24-nov-2026).
- [x] **Disponibilidad (26-nov-2026):** egresos 2001-2025 y urgencias 2008-2026. Período elegido (D1): 2018-2025.
- [x] Descargados 16 ZIP (630 MB; 11,7 GB descomprimidos) a `datos/crudos/deis/zip/`, verificados con `unzip -t`
      y con su SHA-256. Fuentes en `datos/FUENTES.md`.
- [x] **Hallazgo:** los egresos abiertos solo traen el año (sin fecha, mes ni semana), así que no sirven para medir un
      desfase semanal. La base de urgencias sí trae hospitalizaciones diarias por establecimiento (Sección 2: causa 7 =
      hospitalizaciones respiratorias; 27 = en espera de cama). → Reformular la pregunta (decisión D9).
- [x] (26-nov-2026) Script `herramientas/preparar_urgencias.py`: leer cada CSV desde el ZIP (`;`, latin-1), comprobar los códigos de
      causa por `GlosaCausa` año a año, asignar la región a 2018-2022 por `IdEstablecimiento` y escribir el formato largo
      (año, semana, fecha, región, establecimiento, causa, grupo de edad, cantidad) para `particionar.py`.
- [x] (26-nov-2026) Script `herramientas/preparar_egresos.py`: totales anuales por región y diagnóstico respiratorio (J00-J99),
      para validar y como volumen para E3.
- [x] Regiones por código (1-16) en ambas bases, con nombres canónicos en `preparar_urgencias.REGIONES`.
- Resultado: 128 particiones, 52,1 M filas, 270 MB; todos los controles OK (detalle en `datos/FUENTES.md`).
  La espera de cama (causas 27-28) viene siempre en 0: queda fuera de la pregunta.

## Etapa 1 del anteproyecto — Lago en MinIO (hecha el 07-dic-2026)
- [x] `herramientas/a_parquet.py`: 128 particiones a Parquet zstd (270 MB → 125 MB en 60 s); filas y suma iguales
      partición por partición; manifiesto `PFURG1-PARQUET` con el SHA-256 del csv.gz de origen.
- [x] `compose.yaml` con MinIO en 127.0.0.1:9100/9101 (los de la Actividad 3 quedan libres) y `herramientas/lago.py`:
      bucket `lago-urgencias` con `crudo/deis/` (16 ZIP + SHA256SUMS), `urgencias/csv-gz/` y `urgencias/parquet/`.
      275/275 objetos verificados descargando y recalculando el SHA-256. Volver a subir no copia nada.
- [x] Prueba de humo (una corrida, sin medir): DuckDB lee los 52,1 M de filas desde MinIO por S3 en ~0,9 s y da
      la misma suma que el manifiesto.
- [x] **Etapa 2 (07-dic-2026): los workers leen desde MinIO.** `lago.py urls` genera un manifiesto con URLs GET
      prefirmadas (vencen en 24 h; una URL alterada da 403). nodo0 recibe ese manifiesto; los workers no guardan
      particiones ni claves: descargan la partición de cada tarea, verifican tamaño y SHA-256 al vuelo, procesan y
      borran. Cualquier worker puede tomar cualquier tarea (la réplica la da el almacenamiento).
      - Prueba local (`pruebas/probar_minio_local.py`, 2025): normal y worker caído, idénticos a DuckDB.
      - Clúster QEMU, 52,1 M filas, id_causa = 2, una corrida, enchufado: 1 worker 209,8 s; 2 workers 161,2 s
        (**speedup 1,30×, bajo la meta de 1,5×**); worker detenido +20,8 s y VM congelada +15,6 s (timeout 60 s),
        todas idénticas a DuckDB. Descargar cuesta ~3 s por worker. Hipótesis del speedup bajo: cada VM procesa ~35 %
        más lento cuando las dos trabajan a la vez (254 mil filas/s sola, 168 mil en paralelo): comparten 4 núcleos.
- [x] **Comparación con Spark y DuckDB (primera serie, 3 repeticiones; `experimentos/E3_motores/`):** misma consulta,
      todos idénticos. Medianas: DuckDB 0,28 s (Parquet local) y 1,31 s (desde MinIO), Pandas 1,41 s, Spark 3,41 s
      (desde MinIO; la primera repetición 11,7 s), clúster propio 161 s. Gráfico `resultados/graficos/E3_1_motores.png`.
- [ ] nodo3: no se hizo (era lo primero que se recortaba si había atraso).
- [x] **E3 definitivo (14-dic-2026):** 5 repeticiones por caso, intercaladas, enchufado y con registro de CPU. 1 worker
      248,0 s y 2 workers 155,4 s (medianas): **speedup 1,60×**, sobre la meta de 1,5×, pero por pareja va de 1,28 a 1,78
      (IC 95 % de la media geométrica 1,31 a 1,87). Había otros programas abiertos. DuckDB 0,29 s local y 0,92 s desde
      MinIO, Pandas 1,51 s, Spark 3,02 s. Todo idéntico a la referencia. Detalle en `resultados/E3_speedup.md`.
- [ ] Opcional: repetir las fallas con 52,1 M filas (5 veces). Sus costos (+20,8 s y +15,6 s) son de una corrida y no se
      distinguen de la variación normal del clúster (116 a 178 s).

## IA local (agregada el 07-dic-2026, decisiones D10 y D11)
- [x] Servicio `ollama` (0.40.21, solo CPU) en `compose.yaml`, en 127.0.0.1:11435, con el volumen `ollama-modelos`
      (nombre fijo, para que la Actividad 4 lo reutilice). Modelo `qwen3:4b` (2,5 GB).
- [x] `ia/consultas_lago.py`: menú cerrado de 5 consultas (total, peak semanal, ranking, razón de hospitalización,
      desfase 0-4 semanas) sobre el Parquet en MinIO; `ia/asistente.py`: pregunta → consulta validada → respuesta
      con cifras verificadas (plantilla fija si el modelo inventa una cifra).
- [x] **E5 (07-dic-2026, una corrida, 32 preguntas):** 29/32 resultados correctos (91 %); menú 12/12 igual a la
      referencia independiente en csv.gz; mediana 22 s por pregunta, 9,3 tokens/s, Ollama 3,6 GB. Detalle en
      `resultados/ia/E5_qwen3_4b_resumen.md`.
- [x] **Límites de tema (07-dic-2026, pedido de Felipe):** las preguntas ajenas al lago reciben un texto fijo sin
      redacción del modelo, y las preguntas sobre el propio proyecto (de qué se trata, datos, funcionamiento, qué
      preguntar) se responden con textos fijos revisados (consulta `sobre_el_proyecto`). Panel web en `panel/`.
- [x] **Más preguntas posibles (07-dic-2026, pedido de Felipe):** 22 indicadores (antes 4: se suman influenza,
      neumonía, COVID-19, infarto, ACV, accidentes de tránsito, salud mental, hospitalizaciones por causa y otros) y
      6 consultas nuevas: `comparar_anios`, `comparar_regiones`, `por_edad`, `por_establecimiento`, `por_mes` y
      `proporcion`. El panel las dibuja y `preguntas.jsonl` sube a 47.
- [x] **Plan de invierno (07-dic-2026, pedido de Felipe):** consulta `plan_invierno` que, con los inviernos
      2022-2025, dice cuándo empieza el alza, cuándo llega el peak, cuánto sube, qué causas, edades y regiones suben
      más y con cuántas semanas llegan las hospitalizaciones. El texto se arma en código con las cifras del
      resultado (no lo redacta el modelo). Saludos y agradecimientos se responden al instante sin el modelo.
- [x] **La IA como agente (07-dic-2026, pedido de Felipe: «la IA debería poder responder sola»):** en cada paso el
      modelo devuelve un JSON con «consultar» (y la consulta) o «responder» (y su texto). Puede hacer hasta 3 consultas
      y redacta sola, también saludos, preguntas sobre el proyecto y planes de invierno. El programa sigue revisando
      cada número: si uno no calza, le pide corregirlo una vez y, si falla, muestra las cifras del lago. Hallazgo: con
      la función de herramientas de Ollama, qwen3:4b razona en voz alta aunque se le pida no hacerlo (467 a 1.170
      tokens, 1,5 a 4 min por paso); con salida JSON obligatoria no pasa. El modo anterior queda como
      `responder_menu` para comparar.
- [x] **E5 agente contra menú (08-dic-2026):** con 49 preguntas, menú 43/49 (88 %, 33 s por pregunta); agente con
      las primeras instrucciones 36/49 (73 %), con las instrucciones mejoradas 44/49 (90 %, 66 s). Se mejoraron las
      instrucciones, no el código: ciudades → región, lo que el lago no tiene (otro país, años fuera de rango,
      pacientes), «qué regiones» = 5. Como se ajustó mirando esas 49, se midió con 12 preguntas nuevas
      (`ia/preguntas_nuevas.jsonl`): agente 10/12, menú 8/12. Detalle en `resultados/ia/E5_comparacion.md`.
- [ ] Ciudades fuera de las instrucciones (Rancagua, Coyhaique): el modelo de 4B se equivoca de región. Opciones: lista
      completa de capitales regionales en las instrucciones, o probar un modelo más grande si cabe en memoria.
- [x] Repetir el E5 completo (16-dic-2026), con las instrucciones acortadas a la mitad: 45/49 y 10/12 (antes 44/49 y
      10/12), mediana 35 s por pregunta (antes 66 s). El modelo queda siempre cargado y el panel lo precalienta.
      Detalle en `resultados/ia/E5_instrucciones_cortas.md`. Falta comparar con `qwen3:1.7b` (opcional).
- [x] **Accidentes de tránsito en La Araucanía (14-dic-2026):** en 2024 son el 70 % de sus traumatismos, contra 2,8 %
      en el resto del país, y pasa en todos los tipos de establecimiento: otra forma de registrar. El asistente lo avisa.
- [x] Intervalo de confianza por bootstrap en la consulta `desfase` (objetivo 4, 14-dic-2026). El asistente ahora usa
      las mismas semanas que el análisis (68/68 casos iguales) e informa si la ventaja de 1 semana es clara.
- [x] Probado con el modelo encendido (14-dic-2026, 3 preguntas, cifras verificadas): avisa lo de La Araucanía y dice que
      la anticipación es débil. Se reescribió el aviso, porque respondía «correlación alta pero débil».
- [ ] La IA todavía agrega interpretaciones propias que el lago no respalda (p. ej. «reforzar recursos 1 semana antes del
      pico»): la verificación revisa los números, no las frases. Declararlo como limitación o ajustar las instrucciones.
- [ ] Opcional: que la consulta `desfase` también pueda correr en el clúster (motor propio).

## Fase 2 — Clúster (1-2 días)
- [ ] **Espacio de las VM:** con réplica 2, cada worker recibe las 128 particiones (270 MB) y nodo0 también,
      unos 810 MB en total. Los qcow2 de la Guía 2 están en C, que tiene 3,6 GB libres: copiar los tres discos a D
      (unos 700 MB) y arrancar con `-CarpetaDiscos`, o crear discos nuevos en D.
- [ ] Decidir el número de workers y la réplica (D4). Con réplica 2 cada partición vive en dos
      workers, y así se puede reasignar sin mover datos (como HDFS).
- [ ] Si se agrega `nodo3`: otro disco qcow2 con `instalar_nodo.py` y una entrada más en los scripts.
- [x] `herramientas/distribuir.py`: reparto con réplica r en carpetas locales (pruebas) (24-nov-2026).
- [x] `cluster/ejecutar_cluster.py desplegar`: copia el motor y las particiones por scp y las verifica
      en cada nodo con el mismo código del worker (24-nov-2026). Con 2 workers y réplica 2, cada uno
      tiene todas. Falta el reparto parcial por scp cuando haya un nodo3.
- [ ] Medir la RAM que usa un worker procesando la partición más grande (VM de 256 MB).

## Fase 3 — Motor MapReduce (hecha el 24-nov-2026)
- [x] `motor/worker.py`: inventario y tareas; verifica tamaño y SHA-256 antes de procesar, recuenta
      filas y suma al leer, y responde `particion_invalida` si algo no calza.
- [x] `motor/coordinator.py`: planificación «pull» (el worker libre toma la siguiente tarea de la que
      tenga réplica), reduce y validación de cada respuesta contra el manifiesto.
- [x] **Reasignación:** timeout o conexión caída → worker caído y la tarea pasa a otra réplica;
      réplica inválida → solo se descarta esa réplica. Una respuesta por `tarea_id`. Sin réplicas → INCOMPLETO.
- [x] Consultas `serie_semanal` (con filtro) y `total`; escenario `local` como referencia secuencial.
- [x] Pruebas locales (`pruebas/probar_local.py`, 7 escenarios): todas OK e idénticas a Pandas.
- [x] Pruebas en el clúster QEMU real: distribuido y local idénticos a Pandas; fallas reales
      (worker matado, VM congelada con `stop` del monitor, disco dañado en nodo2) → resultado completo y correcto.

Datos del 24-nov-2026 (region-anio, 49 tareas, filtro Respiratoria, una sola corrida, notebook sin
confirmar si estaba enchufado): local 8,50 s · dos workers 5,14 s (speedup ≈ 1,65) · worker matado
8,13 s · VM congelada 6,44 s (incluye el timeout de 5 s) · disco dañado 8,56 s (48 rechazos).
Son preliminares: E3 y E4 los repiten con 5 repeticiones.

## Fase 4 — Experimentos (3 días)
| Exp. | Pregunta | Viene de |
|---|---|---|
| **E1 Formato** | ¿Cuánto se gana en tamaño y en tiempo de lectura con CSV vs CSV.gz vs Parquet? | Guía 1 (PNG → RGB) |
| **E2 Granularidad** | ¿Por región, región-año o región-semana? Tiempo de particionar, de consulta y overhead por tarea. | Guía 2 B y C (240 particiones fue peor) |
| **E3 Escalamiento** | Pandas, DuckDB y Dask en el anfitrión vs. clúster con 1, 2 (y 3) workers: speedup, eficiencia, overhead. | Guía 2 D |
| **E4 Fallas** | Worker detenido, congelado y partición corrupta, con y sin reasignación: ¿resultado correcto? ¿cuánto tiempo extra? | Guía 2 D (prueba de falla) |

- [x] Scripts de E1, E2 y E4 en `experimentos/` y análisis en `herramientas/analizar_experimentos.py` (24-nov-2026).
- [x] **Primera serie (24-nov-2026), PROVISIONAL:** se midió con batería y la CPU bajó al ~41 % del nominal,
      con la velocidad cambiando durante la serie. La correctitud vale (todas idénticas a Pandas); los tiempos solo
      se pueden comparar entre casos intercalados (local vs distribuido dentro de un esquema; fallas dentro de una
      repetición). Resúmenes en `resultados/E*_resumen.md`.
- [x] **Serie definitiva de E1, E2 y E4 (24-nov-2026, 20:34-20:47):** siempre enchufado; CPU al 121 % del
      nominal (mediana de 156 muestras, mín 80 %), en `resultados/cpu_durante_medicion.csv`. 30/30 (E2) y 25/25 (E4)
      idénticas a Pandas. La serie con batería quedó archivada en `resultados/provisional_bateria_20261124/`.
      (Windows 11 no tiene el plan «Alto rendimiento»: se usó «Equilibrado» enchufado y se registró la CPU.)
- [x] E3 escalamiento: serie definitiva el 14-dic-2026 con la base cruda del DEIS (52,1 M filas); speedup 1,60 con
      2 workers. Detalle en `resultados/E3_speedup.md`.
- [x] Registro del entorno: `resultados/entorno.json` (24-nov-2026) y, para E3, `resultados/E3_condiciones.json`
      con la CPU muestreada cada 5 s (`E3_cpu.csv`).
- [x] Al menos 5 repeticiones por caso (D6) y gráficos en `resultados/graficos/`.

Dato preliminar (24-nov-2026, CSV agregado): particionar por región tomó 6 s (17 archivos) y por
región-semana 67 s (2.444 archivos). Las particiones muy finas ya tienen su costo antes de procesar nada.

## Fase 5 — Análisis de salud (2 días, Felipe)
- [x] **Hecho el 14-dic-2026** con `herramientas/analizar_desfase.py` y `graficar_desfase.py` (detalle en
      `resultados/salud/RESUMEN.md`): las atenciones y las hospitalizaciones se mueven casi juntas; la anticipación
      es débil, de alrededor de 1 semana. Interpretación en la sección 10 del informe (redactada por Claude; ver DECLARACION_IA.md).
- [x] Serie semanal de atenciones y hospitalizaciones respiratorias por región.
- [x] Correlación cruzada con desfase de 0 a 4 semanas: ¿con cuántas semanas de anticipación se mueve
      la urgencia respecto de la hospitalización? ¿cambia por región o por grupo de edad?
- [x] Gráfico central: las dos curvas superpuestas para 2-3 regiones y el desfase con mayor correlación.
- [x] Ojo: correlación no es causalidad. Hay que nombrar los factores que confunden (campaña de
      vacunación, capacidad de camas, cambios de registro).

## Fase 6 — Informe, evidencias y entrega (2 días)
- [x] `informe/informe_proyecto.md` → PDF (17-dic-2026, 12 páginas). Las 5 partes de análisis (resumen, lectura de E3,
      timeout, salud y conclusiones) y el párrafo de E5 las redactó Claude a pedido de Felipe (ver DECLARACION_IA.md);
      las marcas de borrador se quitaron el 17-dic-2026 a pedido de Felipe.
- [x] Evidencias: captura de las 3 VM (`evidencias/D_tres_vm.png`, 16-dic-2026, también en el anexo A del informe) y
      logs de despliegue, corridas y fallas en `evidencias/`.
- [ ] Demo en vivo (si se pide), con la secuencia ensayada en el README y el notebook enchufado.
- [x] Repositorio **público** o con el profesor invitado **antes** de entregar el enlace
      (en la Guía 2 quedó privado).
- [ ] No reescribir el historial después del plazo (en la Guía 1 el commit único quedó con
      fecha posterior a la entrega).

**Total estimado: 14-15 días de trabajo.**
