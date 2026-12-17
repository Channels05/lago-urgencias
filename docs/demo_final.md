# Proyecto final — Guion de la presentación (unos 12 minutos, con el panel web)

> Dilo con tus palabras. **HACER** = acción · **DECIR** = idea que tiene que quedar clara.
> Tiempos medidos en el ensayo del 14-12-2026, con el notebook enchufado. Reemplaza a `demo_avance.md` (demo del 10-12).

## Preparación (el mismo día, 15 minutos antes)

1. Enchufar el notebook. Cerrar navegadores, juegos y videos: con otros programas abiertos todo va más lento.
2. Abrir Docker Desktop y esperar *Engine running*.
3. En PowerShell, uno por uno:

```powershell
cd D:\TRABAJO-3-INFRAESTRUCTURA\proyecto-final
```

```powershell
docker compose up -d minio ollama
```

```powershell
python panel/servidor.py
```

4. Abrir http://127.0.0.1:8050. Apretar **A+ Modo presentación** y dejar el tema claro.
5. Sección **3 · Clúster** → **Preparar** [38 s]. Enciende las tres VM y despliega los datos de 2025.
6. Arriba, esperar a que la IA pase de «IA preparándose» a «IA lista» [~1 min]: el panel la precalienta solo al abrirse.
7. Arriba, MinIO, IA, Clúster y Lago en memoria deben tener ✓.
8. Si piden ver las tablas: `python herramientas/ver_tablas.py --lista` (las 5 tablas: urgencias, manifiesto, egresos,
   causas y asignacion) y luego `python herramientas/ver_tablas.py` para la principal (columnas, filas de ejemplo y
   totales por año); `--tabla <nombre>` para otra y `--todas` para todas. Unos 3 s, sin internet. Los archivos en sí: consola de MinIO,
   http://127.0.0.1:9101, bucket `lago-urgencias`.
9. Dejar abierto `informe/informe_proyecto.pdf` como respaldo, y `docs/presentacion_final.pptx` (6 diapositivas con notas
   del orador): la 1 para abrir, la 6 para cerrar, y las demás si algo falla en vivo.

No cerrar la tapa ni suspender: Docker se cierra y hay que empezar de nuevo.

---

## 1. La pregunta (1 min)

**DECIR:** Cada invierno se llenan las urgencias. ¿Se puede saber antes cuándo van a subir las hospitalizaciones? Para
responderlo armé un lago con los datos abiertos del DEIS: 52,1 millones de filas, 16 regiones, 2018 a 2025. Tiene tres
partes: el lago en MinIO, un MapReduce propio sobre tres máquinas virtuales y una IA local que responde en español.

## 2. El lago (1 min) — sección 1

**HACER:** **✓ Verificar integridad** [2 s]. Debe decir 275 de 275.

**DECIR:** El original se guarda tal como lo publica el DEIS. A partir de él se generan dos versiones: `csv.gz` para los
workers y Parquet para los demás motores. Esta verificación compara el tamaño y la firma SHA-256 anotada de cada archivo.

## 3. Los datos y la respuesta (2 min) — sección 2

**HACER:** dejar «Todo el país», 2018 a 2025, atenciones respiratorias. Señalar los inviernos y la caída de 2020-2021.
Después cambiar el indicador a hospitalizaciones respiratorias. Si alcanza, mostrar la figura 6 del informe.

**DECIR:**
- En la pandemia las atenciones bajaron de 5,0 a 1,2 millones, pero de cada 100 se hospitalizaron 2,9, contra 1,7 en 2019.
- **La respuesta:** las atenciones y las hospitalizaciones suben casi juntas. La correlación es 0,831 en la misma semana y
  0,853 una semana después. Hay anticipación, pero es débil.
- Por región, esa ventaja solo es clara en Metropolitana, Ñuble y Maule.
- Aun así sirve un poco: sumar las atenciones baja en 8,5 % el error al pronosticar la semana siguiente.

## 4. El clúster y la falla (3 min) — sección 3

**HACER:** **▶ Correr** [entre 22 y 40 s]. Debe terminar en verde: «mismo resultado que DuckDB».

**DECIR (mientras corre):** nodo0 coordina; nodo1 y nodo2 trabajan. Cada uno descarga una partición con un enlace que
vence, revisa la firma, la procesa y la borra. Las máquinas nunca reciben la clave de MinIO.

**HACER:** **⚡ Provocar falla** [entre 30 y 55 s].

**DECIR (mientras corre):** Ahora mato a un worker a la mitad. El coordinador nota que se cortó la conexión y le pasa esa
tarea al otro. Demora más, porque queda una sola máquina, pero el resultado es idéntico: no se pierde ni se cuenta dos veces.

## 5. ¿Conviene repartir? (2 min) — sección 4

**HACER:** mostrar el gráfico y apretar **▶ Correr DuckDB** [3 s].

| Motor, 52,1 millones de filas, 5 repeticiones | Mediana |
|---|---|
| DuckDB, Parquet local | 0,29 s |
| DuckDB desde MinIO | 0,92 s |
| Pandas | 1,51 s |
| Spark | 3,02 s |
| Clúster propio, 2 workers | 155,4 s |
| Clúster propio, 1 worker | 248,0 s |

**DECIR:**
- Con dos workers mi clúster es **1,60 veces más rápido** que con uno. La meta era 1,5.
- El margen es amplio: en las 5 parejas de corridas fue de 1,28 a 1,78. Por eso repetí y no me quedé con una sola.
- DuckDB gana por lejos, y es esperable: lee columnas en Parquet con todos los núcleos; mis máquinas leen csv.gz con
  Python y una CPU. El clúster es para estudiar el reparto y las fallas, no para ganar en velocidad.

Si preguntan por qué antes dije 1,30: era de una sola corrida.

## 6. La IA local (2 min) — sección 5

**HACER:** preguntar «¿Cómo cambiaron las consultas por influenza entre 2019 y 2024?» [~35 s]. Debe decir que subieron de
95.422 a 125.153, un 31,2 %.

**DECIR (mientras piensa):** Corre en este notebook, sin internet. La IA no calcula: elige consultas de una lista cerrada y
el programa las ejecuta. Después revisa que cada número del texto esté en el resultado. Acertó 45 de 49 preguntas, y 10 de
12 que no se usaron para ajustarla.

> **Si la IA agrega una frase que los datos no dicen** (pasó con versiones anteriores, por ejemplo en Ñuble), úsalo a favor:
> «el programa verifica los números, no las frases; es un límite que declaro en el informe». Con la versión del 16-12 la de
> Ñuble respondió bien (1 semana, 0,836, anticipación pequeña pero clara) y la de influenza sin frases de más.

## 7. Cierre (1 min)

**DECIR:** Las urgencias anticipan poco: las dos series suben casi juntas, con una ventaja débil de alrededor de una semana. En
infraestructura, el resultado se mantiene correcto aunque se caiga una máquina, y repartir solo conviene cuando un equipo
no alcanza. Límites: es un solo notebook, los datos son totales y no pacientes, y una correlación no prueba causa.

---

## Preguntas probables

- **¿Por qué el clúster es tan lento?** Ver el punto 5.
- **¿Por qué no usar Spark directamente?** Está en la comparación. El motor propio sirve para ver por dentro el reparto, los
  reintentos y las fallas.
- **¿Por qué no pusiste tres workers?** Compartirían los mismos 4 núcleos, así que probablemente aportaría poco. No se midió.
- **¿Qué pasa si se cae MinIO?** Los workers no pueden leer. Es el punto único de falla del diseño.
- **¿Cuánto cuesta una falla?** Con los datos chicos y 5 repeticiones: +0,6 s si se detiene un worker y +4,4 s si se congela
  la VM con timeout de 5 s. Con los 8 años hay una sola corrida, así que no es concluyente.
- **¿Por qué no usaste los egresos hospitalarios?** Los datos abiertos solo traen el año, sin fecha.
- **¿Por qué solo urgencias si hablas de hospitalizaciones?** La misma base registra las que salen desde la urgencia.
- **¿Es el mejor modelo de IA?** No se comparó con otros. Cabe en la memoria y alcanza para este uso.
- **¿Por qué La Araucanía tiene tantos accidentes de tránsito?** En 2024 son el 70 % de sus traumatismos, contra 2,8 % en el
  resto. Pasa en todos los tipos de establecimiento: apunta a otra forma de registrar, no a más accidentes.
- **¿Usaste IA para hacer el trabajo?** Sí, y está detallado en `DECLARACION_IA.md`.

El resto está en `DECISIONES.md`: conviene poder explicar cada una sin leer.

## Si algo falla

| Síntoma | Qué hacer |
|---|---|
| El panel no carga datos | Docker está cerrado: abrirlo, `docker compose up -d minio ollama` y recargar la página. |
| «Correr» falla (255, 403 o «sin inventario») | Apretar **Preparar** otra vez y esperar: 8 s si las VM están encendidas, unos 40 s si hay que reencenderlas. Si vuelve a fallar, **Apagar clúster** y después **Preparar**. |
| En la falla no se cae nadie | nodo2 terminó antes del corte: apretar **Provocar falla** otra vez. |
| La IA tarda más de 2 minutos | Seguir hablando; si no llega, pasar al cierre. La segunda pregunta suele ir más rápida. |
| Todo va lento | Revisar que el notebook esté enchufado. |
| No funciona nada | Mostrar el informe en PDF y la evidencia guardada. |

Evidencia del ensayo del 14-12: `evidencias/cluster_correr_minio_20261214_1809.log` y
`evidencias/cluster_falla_detenido_minio_20261214_1809.log`. Experimento completo: `resultados/E3_speedup.md`.

## Al terminar

En el panel, sección Clúster: **Apagar clúster**. Después `Ctrl+C` en la terminal del panel y:

```powershell
docker compose stop
```
