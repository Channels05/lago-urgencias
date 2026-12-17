# Proyecto final — Infraestructura para Ciencia de Datos (INFB6074)

**¿El aumento de consultas respiratorias en las urgencias de Chile anticipa las
hospitalizaciones una o dos semanas después, región por región?**

Para responderlo se monta un **mini data lake distribuido** sobre el clúster QEMU
de la Guía 2: los datos públicos del DEIS (atenciones de urgencia y egresos
hospitalarios) se reparten en particiones verificadas entre los workers Alpine,
un motor MapReduce propio las procesa, y el coordinador **reasigna las tareas**
cuando un worker falla. El rendimiento se compara con Pandas, DuckDB y Dask en
un solo equipo.

> Estado (24-nov-2026): particionado, motor MapReduce y reasignación de tareas funcionando y
> probados en local y en el clúster QEMU real (resultados idénticos a Pandas, también con fallas).
> El proyecto final lleva a cabo el anteproyecto de la Prueba N° 1 (`../prueba-1/anteproyecto/`).
> **07-dic-2026, etapa 1 hecha:** las 128 particiones en Parquet y el lago en MinIO (275 objetos, verificados).

---

## Qué se reutiliza de los trabajos anteriores

| Trabajo | Lo que aporta |
|---|---|
| **Guía 2** | Clúster de 3 VM Alpine en QEMU (`cluster/`), protocolo TCP + JSON, coordinador con hilos y workers con procesos, metodología de speedup, eficiencia y overhead, prueba de falla y Dask como referencia. |
| **Guía 1** | Verificar antes de usar (firma `ETP2` → manifiesto con firma `PFURG1` y SHA-256 por partición), salida reproducible (mismos bytes desde el mismo origen), conversión de formato antes de procesar y evidencias automáticas por el monitor de QEMU. |

## Arquitectura

```
 Anfitrión (Windows)                       Clúster QEMU (red user-mode, 127.0.0.1)
 ┌─────────────────────────┐              ┌──────────────────────────────────────┐
 │ datos/crudos  (DEIS)    │  particionar │ nodo0  coordinador                   │
 │   │                     │ ───────────► │   reparte tareas (hilos), reduce,    │
 │   ▼                     │  scp + mani- │   reasigna si un worker falla        │
 │ datos/particiones/<esq> │  fiesto      │      │ TCP+JSON          │           │
 │   manifiesto.json       │              │      ▼                   ▼           │
 │                         │              │ nodo1 worker        nodo2 worker     │
 │ referencias: Pandas,    │              │  verifica SHA-256,  (réplica de las  │
 │ DuckDB, Dask            │              │  map por partición   particiones)    │
 └─────────────────────────┘              └──────────────────────────────────────┘
```

## Estructura

| Carpeta | Contenido |
|---|---|
| `cluster/` | Scripts de la Guía 2: `iniciar_cluster.ps1` (ahora con `-CarpetaDiscos`, reutiliza los discos de la Guía 2), `detener_cluster.ps1`, `instalar_nodo.py`, `consola_serie.py`, `capturar_evidencia.py`. Nuevo: `ejecutar_cluster.py` (desplegar, correr y provocar fallas reales). |
| `motor/` | Lo que corre en las VM, solo con la biblioteca estándar: `particiones.py` (formato y verificación), `consultas.py` (map y reduce), `worker.py` y `coordinator.py` (reparto y reasignación). |
| `ia/` | Asistente con IA local: `consultas_lago.py` (menú cerrado de 11 consultas sobre 22 indicadores, leídas del Parquet en MinIO con DuckDB), `asistente.py` (agente: la IA decide qué consultar, hasta 3 consultas validadas, y redacta; cada cifra se verifica), `preguntas.jsonl`, `preguntas_nuevas.jsonl` y `evaluar.py` (E5). |
| `herramientas/` | `a_parquet.py` (csv.gz → Parquet), `lago.py` (subir y verificar el lago en MinIO), `particionar.py`, `distribuir.py` (réplicas en carpetas locales), `registrar_entorno.py`, `generar_pdf.py`, `analizar_desfase.py` y `graficar_desfase.py` (resultado de salud, en `resultados/salud/`), `ver_tablas.py` (muestra en la terminal las tablas del proyecto: `--lista` para el catálogo, `--todas` para verlas todas, `--tabla <nombre>` para una). |
| `pruebas/` | `probar_local.py`: 7 escenarios sin VM (normal, local, total, caída, congelamiento, réplica corrupta, sin réplica). |
| `datos/` | `crudos/` (descargas del DEIS) y `particiones/` (generadas). No se suben al repositorio. |
| `experimentos/` | E1-E4, uno por carpeta (fase 4). |
| `resultados/`, `evidencias/` | Mediciones crudas, resúmenes, gráficos, logs y capturas. |
| `informe/` | `informe_proyecto.md` → PDF con `herramientas/generar_pdf.py`. |
| `panel/` | Panel web local (`python panel/servidor.py`, http://127.0.0.1:8050): estado del lago, datos con gráficos, botones del clúster con su consola, comparación E3 y chat con la IA local. |
| `docs/` | `protocolo.md`: mensajes entre el coordinador y los workers. `demo_final.md`: guion de la presentación final con el panel (14-dic-2026). `demo_avance.md`: guion de la demo del avance del 10-dic-2026 (preparación, pasos, tiempos y qué hacer si algo falla). |

Documentos de trabajo: [PLAN.md](PLAN.md) (fases y tareas), [DECISIONES.md](DECISIONES.md)
(lo que decide Felipe, con su justificación) y [DECLARACION_IA.md](DECLARACION_IA.md).

Repositorio: https://github.com/Channels05/lago-urgencias

## Uso (lo que ya funciona)

```powershell
# Data lake en MinIO (copiar env.example a .env primero). Consola web: http://127.0.0.1:9101
docker compose up -d minio
python herramientas/a_parquet.py                    # 128 csv.gz -> Parquet, misma cantidad de filas y suma
python herramientas/lago.py subir                   # ZIP originales, csv.gz y Parquet con sus manifiestos
python herramientas/lago.py verificar --profunda    # descarga cada objeto y recalcula su SHA-256
docker compose stop                                 # detener sin borrar datos

# Workers que leen desde MinIO (etapa 2), con el clúster encendido
python herramientas/lago.py urls --host 10.0.2.2:9100   # URLs prefirmadas (vencen en 24 h)
python cluster/ejecutar_cluster.py desplegar --origen minio
python cluster/ejecutar_cluster.py correr --origen minio --filtro id_causa=2 [--workers-n 1]
python cluster/ejecutar_cluster.py falla --origen minio --tipo detenido     # o congelado
python pruebas/probar_minio_local.py                     # lo mismo sin VM (antes: lago.py urls --host 127.0.0.1:9100)

# E3: la misma consulta en DuckDB, Pandas, Spark (contenedor) y el clúster propio
docker compose --profile job build spark
python experimentos/E3_motores/medir_definitivo.py   # clúster desplegado; 5 repeticiones, unos 40 min, enchufado
python experimentos/E3_motores/speedup.py ; python experimentos/E3_motores/graficar.py

# Asistente con IA local (Ollama en Docker, solo CPU; la primera vez: docker compose exec ollama ollama pull qwen3:4b)
docker compose up -d minio ollama
python ia/asistente.py "¿Con cuántas semanas de anticipación suben las hospitalizaciones en Ñuble?"
python ia/asistente.py -i                           # conversación; salir con una línea vacía
python ia/evaluar.py                                # E5: 49 preguntas con respuesta conocida (modo agente)
python ia/evaluar.py --etiqueta prueba              # lo mismo, guardado aparte (no pisa la evaluación anterior)
python ia/evaluar.py --preguntas ia/preguntas_nuevas.jsonl   # 12 preguntas que no se usaron para ajustar
python ia/evaluar.py --modo menu                    # el modo anterior, para comparar

# Resultado de salud: desfase entre atenciones y hospitalizaciones, con IC 95 % (no necesita Docker ni el clúster)
python herramientas/analizar_desfase.py
python herramientas/graficar_desfase.py
python herramientas/generar_pdf.py                  # informe en PDF

# Particionar el CSV largo de urgencias (tres granularidades)
python herramientas/particionar.py datos/crudos/urgencias_chile_2024_2026.csv --esquema region
python herramientas/particionar.py datos/crudos/urgencias_chile_2024_2026.csv --esquema region-anio
python herramientas/particionar.py datos/crudos/urgencias_chile_2024_2026.csv --esquema region-semana

# Verificar firma, tamaño, SHA-256, filas y suma de cada partición
python herramientas/particionar.py --verificar datos/particiones/region

# Pruebas del motor sin VM (workers en 127.0.0.1), comparadas con Pandas
python pruebas/probar_local.py

# Clúster (discos de la Guía 2)
.\cluster\iniciar_cluster.ps1 -SinVentana
python cluster/ejecutar_cluster.py desplegar --esquema region-anio
python cluster/ejecutar_cluster.py correr --filtro categoria=Respiratoria
python cluster/ejecutar_cluster.py correr --escenario local --filtro categoria=Respiratoria
python cluster/ejecutar_cluster.py falla --tipo detenido     # pkill -9 del worker de nodo2 a mitad de camino
python cluster/ejecutar_cluster.py falla --tipo congelado    # VM nodo2 congelada (monitor QEMU: stop/cont)
python cluster/ejecutar_cluster.py falla --tipo corrupta     # disco dañado en nodo2
.\cluster\detener_cluster.ps1
```

Cada acción del clúster deja un log en `evidencias/` y el resultado y cada intento (JSONL) en
`resultados/crudos/`. No conectar la salida de `iniciar_cluster.ps1` a un pipe (lección de la Guía 2).

Requisitos del anfitrión: Python 3.14 con pandas, pyarrow, duckdb y dask; QEMU 11 con WHPX.
Los workers solo necesitan Python 3 de Alpine (sin dependencias).

## Datos

- **Atenciones de urgencia (DEIS-MINSAL), 2024-2026:** el CSV largo de 449.806 filas
  (57.634.848 atenciones) armado para el proyecto de Visualización de datos.
- **Egresos hospitalarios (DEIS-MINSAL):** por descargar. Ver fase 1 de `PLAN.md`.
- Solo datos públicos y agregados. No hay datos que identifiquen a pacientes.
