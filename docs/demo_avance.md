# Avance del proyecto final — Guion de la demo (jueves 10-12-2026, unos 10 minutos)

> ⚠️ **Guion antiguo.** Para la presentación final usar [demo_final.md](demo_final.md); las cifras de aquí son del 10-12-2026.
>
> Dilo con tus palabras. **HACER** = acción · **DECIR** = texto. Sin presentación: solo terminal, consola de MinIO y un gráfico.
> Los tiempos entre corchetes son los medidos en el ensayo del 07-12-2026, con el notebook enchufado.

## Opción recomendada: todo desde el panel web

La demo completa se puede hacer desde una sola página, sin escribir comandos durante la presentación:

```powershell
cd D:\TRABAJO-3-INFRAESTRUCTURA\proyecto-final
docker compose up -d minio ollama
python panel/servidor.py
```

Abrir http://127.0.0.1:8050. Arriba, los indicadores deben decir MinIO, IA, Clúster y Lago en memoria con ✓. Antes de
empezar, en la pestaña **Clúster** apretar **Preparar** (≈45 s: enciende las VM, firma las URL y despliega 2025) y hacer
una pregunta en **Asistente IA** para calentar el modelo.

La barra lateral tiene los pasos numerados en el orden de la demo, y cada sección termina con un botón «Siguiente».
Para proyectar conviene el botón **A+ Modo presentación** (agranda todo); el tema claro se ve mejor en un proyector.

| Paso del guion | Sección de la página | Qué apretar |
|---|---|---|
| 2. Lago | 1 · El lago | **✓ Verificar integridad**; sale «Todo intacto: 275 de 275» |
| (extra) Datos | 2 · Explorar datos | Cambiar «¿Qué quieres ver?» o «¿Dónde?»; clic en una región del gráfico |
| 3. Clúster | 3 · Clúster | **▶ Correr**; barra de progreso, nodos «trabajando» y al final el mensaje verde «mismo resultado que DuckDB» |
| 4. Falla | 3 · Clúster | **⚡ Provocar falla**; nodo2 queda en rojo y el mensaje dice que se cayó y aun así el resultado es idéntico |
| 5. Comparación | 4 · Comparación | Mostrar el gráfico y **▶ Correr DuckDB** |
| 6. IA | 5 · Asistente IA | Recomendado: «¿Qué podríamos hacer para el próximo invierno?» (cuándo sube, cuánto, qué causas, edades y regiones, con cifras reales y el gráfico de 2022-2025). Luego un ejemplo (Ñuble) o una pregunta del público: causas (influenza, neumonía, COVID-19, infarto, accidentes, salud mental…), comparar años o regiones, mes, edad, tipo de establecimiento, porcentaje. Si preguntan otra cosa (p. ej. fútbol), responde que está fuera del tema |

Los comandos de abajo siguen sirviendo como respaldo si la página falla.

## Preparación (el mismo jueves, a menos de 30 minutos de empezar)

Las URL prefirmadas vencen en 24 h y Ollama descarga el modelo de la memoria a los 30 min sin uso, así que esto se hace el
mismo día y poco antes. **HACER:** notebook enchufado, Docker Desktop en *Engine running*, terminal PowerShell con letra grande.

```powershell
cd D:\TRABAJO-3-INFRAESTRUCTURA\proyecto-final
$env:PYTHONIOENCODING = "utf-8"
docker compose up -d minio ollama
.\cluster\iniciar_cluster.ps1 -SinVentana
```

[22 s] Después:

```powershell
python herramientas/lago.py urls --host 10.0.2.2:9100
python cluster/ejecutar_cluster.py desplegar --origen minio --anio 2025
```

[8 s] Debe decir 16 particiones y 7.758.796 filas, y que las tres VM descargaron una partición de prueba. Por último, calentar
la IA (la primera pregunta carga el modelo en memoria):

```powershell
python ia/asistente.py "¿Cuántas atenciones de urgencia hubo en Chile en 2025?"
```

[15 s] Debe terminar en `cifras verificadas`. Dejar abiertos:

- la consola de MinIO en http://127.0.0.1:9101, ya con la sesión iniciada (usuario y clave en `.env`; no mostrar el archivo);
- el gráfico `resultados/graficos/E3_1_motores.png`;
- la terminal limpia (`cls`).

---

## Paso 1 — Qué es el proyecto (1 min)

**DECIR:** «Mi proyecto es un lago de datos de las atenciones de urgencia de Chile, con los datos abiertos del DEIS de 2018
a 2025: son 52,1 millones de filas, 16 regiones. Tiene tres partes: un lago en MinIO que guarda el original y versiones
procesadas; un motor MapReduce propio que corre en un clúster de tres máquinas virtuales QEMU; y un asistente de IA local
que responde preguntas en español sobre los datos sin salir del notebook. Hoy muestro las tres funcionando.»

---

## Paso 2 — El lago (1 min 30 s)

**HACER:** correr los dos comandos y después pasar a la consola de MinIO y abrir el bucket `lago-urgencias`.

```powershell
python herramientas/lago.py listar
python herramientas/lago.py verificar
```

[4 s] Sale `crudo/deis/` con 17 objetos (645 MB), `csv-gz` con 129 (270 MB), `parquet` con 129 (125 MB) y
`275/275 OK`.

**DECIR:** «El lago tiene tres zonas. `crudo` guarda los ZIP tal como los publica el DEIS, con su SHA-256, para poder
reprocesar siempre desde el original. `csv-gz` es lo mismo partido por región y año, que es lo que leen los workers. Y
`parquet` es la versión en columnas, que ocupa la mitad y la usan DuckDB y Spark. Cada zona tiene un manifiesto, y la
verificación compara el tamaño y el hash de los 275 objetos: están todos bien.»

---

## Paso 3 — El clúster lee desde el lago (2 min)

**HACER:** correr la consulta. Mientras corre (unos 25 s), explicar.

```powershell
python cluster/ejecutar_cluster.py correr --origen minio --filtro id_causa=2 --etiqueta demo
```

[25 s] Termina con `COMPLETO: 848 filas de resultado, suma 5,158,544` y `IDÉNTICO (848 filas)`.

**DECIR (mientras corre):** «La consulta es la serie semanal de atenciones respiratorias por región. nodo0 coordina y
nodo1 y nodo2 trabajan; cada VM tiene 256 MB y una CPU. El coordinador le pasa a cada worker una partición y una URL
firmada de MinIO que vence en 24 horas. El worker descarga, revisa el tamaño y el SHA-256 mientras baja, procesa y borra
el archivo. Para la demo uso solo 2025, que son 7,8 millones de filas; los ocho años completos tardan 161 segundos con dos
workers.»

**DECIR (al terminar):** «El resultado se compara automáticamente con DuckDB, que es una referencia independiente, y da
idéntico.»

---

## Paso 4 — Falla en vivo (1 min 30 s)

**HACER:** correr la misma consulta, pero matando el worker de nodo2 a los 8 segundos.

```powershell
python cluster/ejecutar_cluster.py falla --origen minio --tipo detenido --retraso 8
```

[35 s] Debe aparecer `worker de nodo2 detenido con pkill -9`, una línea `worker_caido`, `reintentos 1` y otra vez
`IDÉNTICO (848 filas)`.

**DECIR:** «Ahora mato el proceso del worker de nodo2 a la mitad. El coordinador nota que la conexión se cerró, marca a
nodo2 como caído y le pasa su partición pendiente a nodo1. Tarda un poco más, 30 segundos en vez de 23, pero el resultado
es el mismo. También probé congelar la VM entera desde el monitor de QEMU y se recupera igual.»

---

## Paso 5 — ¿Y cuánto cuesta? (1 min 30 s)

**HACER:** correr DuckDB sobre el mismo lago y después mostrar el gráfico.

```powershell
python herramientas/consulta_duckdb.py --anio 2025
python herramientas/consulta_duckdb.py
```

[3 s] 2025: 0,16 s. Los ocho años: 52.101.108 filas en 0,92 s.

> **Cifras posteriores a la demo (14-dic-2026), para la defensa:** E3 definitivo con 5 repeticiones: 2 workers 155,4 s, 1 worker
> 248,0 s, **speedup 1,60×** (por pareja, de 1,28 a 1,78). Las cifras de abajo son de la primera serie, de una corrida.

**DECIR:** «Esto es lo honesto: la misma consulta, leyendo el mismo Parquet desde MinIO, en DuckDB tarda menos de un
segundo para los ocho años. Mi clúster tarda 161. En el gráfico está la primera serie del experimento E3: DuckDB, Pandas
y Spark en un solo equipo, y mi clúster en azul. Todos dan exactamente el mismo resultado. El clúster no está para ganar en
velocidad: está para entender cómo se reparte el trabajo y qué pasa cuando falla una máquina. Lo que sí no se cumplió es el
speedup: con dos workers es 1,30 veces, y la meta era 1,5. Mi hipótesis es que las VM comparten los cuatro núcleos del
notebook; eso lo mido en el E3 definitivo.»

| Motor | Mediana, 52,1 M filas |
|---|---|
| DuckDB, Parquet local | 0,28 s |
| DuckDB, Parquet desde MinIO | 1,31 s |
| Pandas + pyarrow, Parquet local | 1,41 s |
| Spark local[*] desde MinIO | 3,41 s |
| Clúster propio, 2 workers | 161,2 s |
| Clúster propio, 1 worker | 209,8 s |

---

## Paso 6 — La IA local (1 min 30 s)

**HACER:** hacer la pregunta. Tarda alrededor de 1 minuto (70 s en el ensayo del 08-12, enchufado).

```powershell
python ia/asistente.py "¿Con cuántas semanas de anticipación las consultas respiratorias anuncian las hospitalizaciones en Ñuble?"
```

[70 s] Responde: 1 semana, correlación 0,837, y `cifras verificadas`. Hace una sola consulta (`desfase`, Ñuble).

**DECIR (mientras piensa):** «El modelo es Qwen3 de 4 mil millones de parámetros, corriendo en Ollama dentro de Docker,
sin internet. Funciona como agente: en cada paso decide si consultar el lago o responder, con salida JSON obligatoria.
La IA no calcula nada: elige consultas de una lista cerrada, hasta tres, y el programa las valida y las ejecuta con
DuckDB. Después la IA redacta, y el programa revisa que cada número del texto esté en los resultados; si uno no calza,
le pide corregirlo una vez y, si sigue mal, muestra las cifras del lago.»

**DECIR (al terminar):** «La evaluamos con 49 preguntas de respuesta conocida: el resultado fue correcto en 44. Como las
instrucciones se ajustaron mirando esos fallos, la medimos también con 12 preguntas nuevas que no se usaron para
ajustar: 10 de 12 en modo agente, contra 8 de 12 del modo anterior. Tarda el doble, unos 60 segundos por pregunta.»

Si preguntan por los fallos: con ciudades que no están en sus instrucciones (Rancagua, Coyhaique) el modelo de 4B se
equivoca de región, pero dice cuál usó. Detalle en `resultados/ia/E5_comparacion.md`.

---

## Paso 7 — Cierre y lo que falta (1 min)

**DECIR:** «Lo que está listo: el lago con sus tres zonas verificadas, el clúster leyendo desde MinIO con tolerancia a
fallas, la comparación con otros motores y el asistente local. Lo que falta para la entrega: el E3 definitivo con cinco
repeticiones y registro de CPU para explicar el speedup, un intervalo de confianza para el desfase, el análisis por
región y el informe. Gracias.»

---

## Si algo falla

| Síntoma | Qué hacer |
|---|---|
| Docker no responde | Abrir Docker Desktop, esperar *Engine running* y `docker compose up -d minio ollama`. Los datos y el modelo están en volúmenes y no se pierden. |
| `403` o error de descarga en los workers | Vencieron las URL: repetir `lago.py urls --host 10.0.2.2:9100` y `desplegar --origen minio --anio 2025`. |
| Una VM no responde | `.\cluster\detener_cluster.ps1`, después `iniciar_cluster.ps1 -SinVentana` y `desplegar` (unos 30 s). |
| En la falla no aparece `worker_caido` | nodo2 terminó antes del corte: repetir con `--retraso 5`. |
| La IA tarda más de dos minutos | El modelo se descargó de la memoria: esperar; la segunda pregunta ya va más rápida. Las de planificación (invierno) tardan de 2 a 3 min aunque todo esté bien. |
| «Correr» falla con `falló (255)` o «sin inventario: Connection reset» | Los workers no están corriendo: el despliegue no terminó (pasó el 08-12 justo después de encender las VM). Apretar «Preparar» otra vez; ahora el despliegue espera hasta 2 min a que las VM acepten SSH. |
| Tras suspender el notebook, Docker no responde | Docker Desktop se cierra al hibernar: abrirlo y `docker compose up -d minio ollama` (pasó el 08-12). |
| Todo va más lento que en el ensayo | Revisar que el notebook esté enchufado: con batería, el 07-12 la consulta tardó 33 s y la falla 54 s, en vez de 23 s y 30 s. |
| No hay tiempo o nada funciona | Mostrar la evidencia guardada (abajo). |

Evidencia guardada del ensayo y de las corridas completas:

- versión corta 2025: `evidencias/cluster_correr_minio_20261207_1910.log` y `evidencias/cluster_falla_detenido_minio_20261207_1910.log`;
- ocho años, 2 y 1 workers: `evidencias/cluster_correr_minio_20261207_1848.log` y `evidencias/cluster_correr_minio_20261207_1851.log`;
- fallas con los ocho años: `evidencias/cluster_falla_detenido_minio_20261207_1855.log` y `evidencias/cluster_falla_congelado_minio_20261207_1858.log`;
- E3: `resultados/E3_motores_resumen.md`; E5: `resultados/ia/E5_comparacion.md` (agente contra menú).

## Preguntas probables

- **¿Por qué el clúster es tan lento?** Lee csv.gz con Python puro en VM de 256 MB y una CPU, y DuckDB lee Parquet en
  columnas con todos los núcleos. La comparación era parte del plan desde el anteproyecto.
- **¿Por qué no usar Spark directamente?** Spark está en la comparación como referencia; el motor propio es para ver por
  dentro el reparto, los reintentos y las fallas.
- **¿La IA puede inventar cifras?** Puede escribir una mal, pero el programa revisa cada número contra el resultado y, si
  no está, le pide corregirlo y, si sigue mal, muestra las cifras del lago. Los límites: no detecta un número que sí
  está en el resultado pero se usa con otro significado, ni una afirmación falsa sin cifras; está anotado en el E5.
- **¿Por qué La Araucanía tiene tantos accidentes de tránsito?** Así viene en los datos del DEIS: cerca de 9 veces
  más que cualquier otra región todos los años. Probablemente esa región registra la causa de otra forma; falta
  revisarlo.

## Al terminar

```powershell
.\cluster\detener_cluster.ps1
```

```powershell
docker compose stop
```
