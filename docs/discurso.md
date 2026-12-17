# Discurso de la presentación (sigue las 6 diapositivas; unos 4 minutos hablando y 8 con la demo)

> Para ensayar en voz alta y decirlo con tus palabras, no para leerlo. **[Diapo N]** = qué diapositiva va en pantalla;
> **[Panel]** = cambiar al panel y apretar eso. Preparación y qué hacer si algo falla: `docs/demo_final.md`.

---

## [Diapo 1] La pregunta

Cada invierno las urgencias se llenan por enfermedades respiratorias y después faltan camas. Mi pregunta fue: **¿las
urgencias respiratorias anticipan las hospitalizaciones?** Para responderla usé los datos abiertos del DEIS: 52,1
millones de filas, de las 16 regiones, entre 2018 y 2025.

## [Diapo 2] Del dato público al análisis

El proyecto tiene tres capas. Los datos del DEIS se preparan en 128 particiones, una por región y año, cada una con su
firma, su número de filas y su suma. Todo queda en un lago en MinIO: los originales sin tocar, una versión en csv.gz y
otra en Parquet. Desde el lago leen tres cosas: mi clúster propio, DuckDB y los otros motores para comparar, y un
asistente con IA local. Todo se maneja desde este panel.

**[Panel · sección 1 · Verificar integridad]** Los 275 archivos están y sus firmas calzan.

## [Diapo 3] Sí, pero muy poco

La respuesta es: **sí, pero muy poco.** La correlación entre atenciones y hospitalizaciones es 0,83 en la misma semana
y 0,85 una semana después: suben casi al mismo tiempo. La ventaja de mirar una semana antes solo es clara en 3 de 16
regiones, y mejora el pronóstico de la semana siguiente en un 8,5 %. Sirve como señal temprana de que empezó la ola,
no para planificar camas con un mes de anticipación.

**[Panel · sección 2, opcional]** Aquí se ven los inviernos y el hueco de la pandemia.

## [Diapo 4] El resultado sigue correcto aunque se caiga una máquina

Mi clúster son tres máquinas virtuales: nodo0 coordina y nodo1 y nodo2 trabajan. El coordinador arma una tarea por
partición; cada worker libre pide la siguiente, la descarga con un enlace que vence en 24 horas, revisa su firma, la
procesa y la borra. El coordinador suma los parciales: eso es el MapReduce.

**[Panel · sección 3 · Correr]** Mientras corre: las máquinas nunca tienen la clave del lago. [Verde.] El resultado es
idéntico al de DuckDB.

**[Panel · Provocar falla]** Ahora apago un worker a la mitad. Su tarea pasa al otro, y una respuesta atrasada se
descarta para no contar nada dos veces. [Resultado.] Demoró más, pero el resultado es idéntico.

## [Diapo 5] Repartir funciona, pero aquí basta un solo equipo

Con dos workers mi clúster es **1,60 veces más rápido** que con uno; la meta era 1,5, y lo medí cinco veces. Pero
DuckDB hace la misma consulta en 0,3 segundos, contra 155 de mi clúster. No es por repartir: mis workers leen fila por
fila con Python y un procesador, y comparten el notebook. **Distribuir conviene cuando los datos no caben en un
equipo.**

**[Panel · sección 4 · Correr DuckDB]** Aquí está en vivo.

**[Panel · sección 5 · «¿Cómo cambiaron las consultas por influenza entre 2019 y 2024?»]** Por último, la IA local. Corre
sin internet y **no calcula nada**: elige una consulta de una lista cerrada, el programa la ejecuta y revisa que cada
número de la respuesta esté en el resultado. [Subieron un 31,2 %.] Acertó 45 de 49 preguntas de prueba.

## [Diapo 6] Tres ideas para llevarse

Las consultas anticipan las hospitalizaciones, pero muy poco. El lago está verificado y el resultado es correcto aunque
se caiga una máquina. Y repartir solo conviene cuando un equipo no alcanza. Los límites: un solo notebook, cifras
totales y no de pacientes, sin dividir por población, y una correlación no prueba causa. Gracias; ¿preguntas?

---

## Si el profesor pregunta

- **¿Por qué tu clúster es tan lento?** No es por repartir, es cómo procesa cada nodo: Python fila por fila, un
  procesador. DuckDB lee solo las columnas que usa, en código compilado y con 8 hilos.
- **¿Cómo decides que un worker se cayó?** Con un tiempo límite de 60 s; la tarea más larga demoró 18 s, y en 10
  corridas nunca se dio por caído a uno que solo estaba lento.
- **¿Por qué antes tenías 1,30?** Era una sola corrida; con cinco, la mediana fue 1,60 (entre 1,28 y 1,78).
- **¿Por qué no usaste Spark directamente?** Lo usé para comparar; con mi motor pude ver por dentro el reparto y las fallas.
- **¿Qué pasa si se cae MinIO?** Los workers no pueden leer: es el punto único de falla.
- **¿Por qué no los egresos hospitalarios?** Los datos abiertos solo traen el año, no la fecha.
- **¿Qué falla la IA?** Confunde ciudades que no conoce, como Rancagua, y a veces agrega frases; el programa verifica
  los números, no las frases.
- **¿Usaste IA para hacer el trabajo?** Sí, y está detallado en `DECLARACION_IA.md`.
