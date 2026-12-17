# Proyecto final: ¿las urgencias respiratorias anticipan las hospitalizaciones? Un data lake distribuido sobre QEMU

Felipe Canales Huerta — Infraestructura para Ciencia de Datos (INFB6074), UTEM, segundo semestre de 2026

Repositorio con el código, los datos preparados, los resultados y las evidencias: https://github.com/Channels05/lago-urgencias

<!-- BORRADOR (16-dic-2026). Las 5 partes marcadas «Borrador de Claude» las escribió Claude a pedido de Felipe; falta su revisión. -->

## 1. Resumen

<!-- Borrador de Claude (16-dic-2026), por revisar: ver DECLARACION_IA.md -->
Cada invierno las consultas respiratorias saturan las urgencias. Este proyecto pregunta si el aumento de atenciones
respiratorias anticipa las hospitalizaciones respiratorias de las semanas siguientes. Para responderlo se integraron las
8 bases anuales de urgencias del DEIS (2018-2025, 52,1 millones de filas) en un data lake en MinIO, con particiones
verificadas por SHA-256, filas y suma. Las consultas se procesan con un motor MapReduce propio sobre 3 VM QEMU, que
reasigna las tareas cuando un worker falla, y se comparan con DuckDB, Pandas y Spark. Con 2 workers el clúster es 1,60
veces más rápido que con 1 (meta: 1,5), y con fallas inyectadas el resultado siempre fue completo e idéntico a la
referencia. Aun así, DuckDB en un solo equipo responde en 0,3 s lo que al clúster le toma 155 s. En salud, las dos
series suben casi juntas (correlación 0,83 en la misma semana y 0,85 una semana después): las atenciones anticipan las
hospitalizaciones en cerca de una semana, pero esa ventaja es pequeña y solo es clara en 3 de 16 regiones.

## 2. Problema y pregunta de salud

Cada invierno el aumento de consultas respiratorias presiona las urgencias. El Ministerio de Salud publica esas
atenciones como datos abiertos, pero en archivos anuales grandes, con formatos que cambian entre años y sin región en
2018-2022. Este proyecto las integra en un data lake y responde:

**¿El aumento de atenciones respiratorias en urgencia anticipa las hospitalizaciones respiratorias desde urgencia en las
semanas siguientes, región por región, en 2018-2025?**

La idea inicial era usar los egresos hospitalarios, pero los datos abiertos solo traen el año del egreso. Por eso se usan
las hospitalizaciones que registra la misma base de urgencias, que sí tienen fecha.

## 3. Marco teórico

- **Data lake y almacenamiento de objetos.** El dato original se guarda sin modificar y las versiones procesadas se
  generan a partir de él. Al separar almacenamiento y cómputo, cualquier máquina puede leer cualquier partición.
- **Formato columnar.** Parquet guarda cada columna por separado y comprimida. Una consulta que usa pocas columnas lee
  solo esas.
- **MapReduce** (Dean y Ghemawat, 2004). Cada worker aplica *map* a una partición y entrega un resultado parcial; el
  coordinador los combina con *reduce*. Funciona sin intercambio entre workers porque la suma es asociativa.
- **Tolerancia a fallas.** Si un worker no responde, su tarea se asigna a otro. Para que el resultado siga siendo correcto,
  cada tarea se cuenta una sola vez.
- **Speedup y eficiencia.** Speedup = t(1 worker) / t(n workers); eficiencia = speedup / n.

## 4. Datos: fuentes, preparación y privacidad

Son 8 archivos anuales de atenciones de urgencia del DEIS, de 2018 a 2025, con 9,4 GB descomprimidos. Traen un registro
por establecimiento, día y causa, con totales por grupo de edad.

| Control | Resultado |
|---|---|
| Filas en formato largo | 52.101.108, en 128 particiones (16 regiones × 8 años) |
| Suma por año igual al original | 8 de 8 años |
| Filas sin región asignada | 0 (2018-2022 por establecimiento o servicio de salud) |
| Códigos de causa usados | mismo significado en los 8 años |
| Tamaño | csv.gz 270 MB; Parquet zstd 125 MB |

Los detalles y los SHA-256 están en `datos/FUENTES.md`.

**Privacidad.** Son datos públicos y agregados: no hay registros de pacientes.

**Problemas de calidad encontrados:**

- **Egresos sin fecha:** solo traen el año, por lo que no sirven para medir semanas.
- **Espera de cama (causas 27 y 28):** siempre viene en 0.
- **Días atípicos de hospitalizaciones:** por ejemplo, un hospital de Antofagasta registra 282 hospitalizaciones
  respiratorias el 20-nov-2019, cuando toda la región suma 1.506 en ese año. Afectan sobre todo a Antofagasta, Magallanes,
  Tarapacá y O'Higgins.
- **Accidentes de tránsito en La Araucanía:** en 2024 son el 70 % de los traumatismos de la región, contra 2,8 % en el
  resto del país, y ocurre en todos los tipos de establecimiento. Apunta a otra forma de registrar, así que esa causa no
  se puede comparar entre regiones.

## 5. Arquitectura

| Capa | Tecnología | Función |
|---|---|---|
| Almacenamiento | MinIO (S3) en Docker | `crudo/` (ZIP originales), `urgencias/csv-gz/` y `urgencias/parquet/` |
| Cómputo propio | 3 VM QEMU con Alpine (256 MB, 1 vCPU) | un coordinador y dos workers, en Python sin dependencias |
| Referencias | DuckDB, Pandas y Spark | comprobar los resultados y comparar tiempos |
| Consulta | Panel web y asistente con IA local (Ollama, `qwen3:4b`) | explorar el lago en español |

- **Verificación.** Un manifiesto guarda el SHA-256, las filas y la suma de cada partición. Los 275 objetos del lago se
  verificaron descargándolos y recalculando el SHA-256.
- **Acceso de los workers.** Cada tarea incluye una URL prefirmada de solo lectura que vence en 24 horas. Las VM nunca
  reciben la clave de MinIO.

## 6. Motor MapReduce y reasignación de tareas

1. El coordinador pide el inventario a los workers y arma una tarea por partición.
2. Cada worker libre toma la siguiente tarea (planificación *pull*), así la carga se equilibra sola.
3. El worker descarga la partición, verifica tamaño y SHA-256, la procesa y la borra.
4. El coordinador acepta la respuesta solo si las filas y la suma calzan con el manifiesto.
5. Si hay timeout o se corta la conexión, la tarea pasa a otro worker. Una respuesta atrasada se registra y se descarta.
6. Si una tarea no se pudo completar, el resultado es INCOMPLETO y no se informa una suma parcial.

El protocolo completo está en `docs/protocolo.md`.

## 7. Diseño de los experimentos

| Experimento | Pregunta | Datos | Repeticiones |
|---|---|---|---|
| E1 Formato | ¿Cuánto se gana con csv.gz y Parquet? | 449.806 filas | 5 |
| E2 Granularidad | ¿De qué tamaño conviene cada partición? | 449.806 filas | 5 |
| E3 Motores y escalamiento | ¿Cuánto tarda cada motor, y 1 contra 2 workers? | 52,1 M filas | 5 |
| E4 Fallas | ¿El resultado sigue correcto? ¿Cuánto cuesta? | 449.806 filas; además, 1 corrida por falla con 52,1 M | 5 |
| E5 Asistente | ¿La IA elige bien la consulta? | 49 preguntas, más 12 nuevas | 1 |

Todo se ejecutó en un notebook con i5-1135G7 (4 núcleos) y 15,8 GB de RAM. Los experimentos E1 a E4 se midieron enchufado y
registrando la CPU cada 5 segundos. Una primera serie con batería se descartó, porque la CPU bajaba a cerca del 41 %.

## 8. Resultados de rendimiento y correctitud

**E1. Formato.** Parquet zstd ocupa 48 veces menos que el CSV, y csv.gz 21 veces menos. DuckDB resuelve la consulta en
0,015 s con Parquet y en 0,64 s con CSV. En la VM, descomprimir csv.gz cuesta un 21 % más de tiempo.

![Figura 1: tamaño por formato](../resultados/graficos/E1_1_tamano.png)

**E2. Granularidad.** Dividir por región o por región y año da un speedup de 1,6 con dos workers. Dividir por semana (2.444
archivos) es 4 veces más lento que un solo nodo: coordinar cada tarea cuesta 5 ms, más que calcularla.

![Figura 2: speedup según la granularidad](../resultados/graficos/E2_2_speedup.png)

**E3. Motores, con 52,1 millones de filas.** Todos entregan las mismas 6.704 filas de resultado.

| Motor | Mediana (s) | Mínimo a máximo (s) |
|---|---|---|
| DuckDB, Parquet local | 0,29 | 0,28 a 0,30 |
| DuckDB, Parquet desde MinIO | 0,92 | 0,90 a 1,71 |
| Pandas, Parquet local | 1,51 | 1,47 a 1,56 |
| Spark local, desde MinIO | 3,02 | 2,41 a 11,13 |
| Clúster propio, 2 workers | 155,4 | 116,1 a 178,0 |
| Clúster propio, 1 worker | 248,0 | 201,4 a 273,5 |

- El speedup con 2 workers es **1,60** (eficiencia 0,80), sobre la meta de 1,5 del anteproyecto.
- **El margen es amplio.** En las 5 parejas el speedup va de 1,28 a 1,78 y 3 superan 1,5. El IC 95 % de la media
  geométrica (1,56) es 1,31 a 1,87, así que no se puede asegurar que siempre se cumpla la meta.
- Cada worker procesa 210 mil filas por segundo cuando trabaja solo y 168 mil cuando trabajan los dos. Una explicación
  posible es que las VM comparten los 4 núcleos del notebook: con las dos trabajando, la CPU también bajó su frecuencia.
- El notebook tenía otros programas abiertos, que en la pareja 2 ocuparon casi 4 de los 8 hilos. No se descartó ninguna
  corrida. Una medición previa, de una sola corrida por caso, había dado 1,30.

![Figura 3: la misma consulta en cada motor](../resultados/graficos/E3_1_motores.png)

<!-- Borrador de Claude (16-dic-2026), por revisar: ver DECLARACION_IA.md -->
**Por qué el clúster propio es más lento.** La diferencia no viene de distribuir, sino de cómo procesa cada nodo. Los
workers son VM de 1 vCPU y 256 MB, con Python sin dependencias: descargan la partición en csv.gz, la descomprimen y
leen cada fila como texto, una por una. Así cada worker procesa unas 210 mil filas por segundo. DuckDB, en cambio, lee
Parquet (solo las columnas que usa la consulta), calcula sobre bloques de valores en código compilado y usa los 8 hilos
del notebook sin red de por medio: las 52,1 millones de filas le toman 0,29 s. A eso se suma que las dos VM comparten
los mismos 4 núcleos, por lo que agregar un worker no agrega un computador nuevo. El speedup de 1,60 mide que el motor
reparte bien el trabajo, no que distribuir sea la mejor opción para este volumen: 125 MB en Parquet caben de sobra en
un solo equipo.

**Cuándo convendría distribuir.** Cuando los datos no caben en un equipo (cientos de GB o más), cuando ya están
repartidos en varias máquinas y moverlos cuesta más que procesarlos donde están, o cuando el cálculo por fila es caro
(por ejemplo, un modelo por establecimiento). En ese caso cada worker debería usar un motor eficiente, como DuckDB o
Arrow sobre Parquet, y correr en máquinas físicas distintas. El reparto de tareas y la reasignación que se construyeron
aquí siguen sirviendo igual.

<!-- Borrador de Claude (17-dic-2026), por revisar: ver DECLARACION_IA.md -->
**E5. Asistente con IA.** La IA no calcula. Lee la pregunta y elige una de 11 consultas sobre 22 indicadores, con sus
parámetros; el programa la ejecuta con DuckDB sobre el Parquet del lago, y la IA redacta la respuesta con ese resultado.
Antes de mostrarla, el programa revisa que cada cifra del texto esté en el resultado; si alguna no está, reemplaza el
texto por una plantilla. Se usó `qwen3:4b` en Ollama, solo con CPU, una corrida y temperatura 0.

| | 49 preguntas de ajuste | 12 preguntas nuevas |
|---|---|---|
| Resultado correcto (igual al de la consulta esperada) | 45 (92 %) | 10 |
| Tiempo por respuesta, mediana | 34,8 s | 29,5 s |

- De las 49 respuestas, 37 pasaron la verificación de cifras con el texto del modelo y 2 se reemplazaron por la
  plantilla. Otras 9 no necesitaban datos (saludos o preguntas sobre el proyecto) y 1 recibió el texto fijo de «fuera
  del tema».
- Una referencia independiente, calculada sobre los csv.gz, dio lo mismo que el menú de consultas en 14 de 14 casos.
- Cuando falla no inventa cifras: consulta algo distinto de lo pedido, como las hospitalizaciones por COVID en vez del
  total, o se equivoca de región con ciudades que no están en sus instrucciones (Rancagua, Coyhaique).
- Acortar sus instrucciones a la mitad bajó la mediana de 66 a 35 s por respuesta, con un acierto similar (55 de 61
  preguntas, antes 54). Detalle en `resultados/ia/E5_instrucciones_cortas.md`.

## 9. Análisis de fallas

En todas las pruebas el resultado fue completo e idéntico a la referencia.

| Falla (449.806 filas, 5 repeticiones) | Mediana (s) | Costo extra (s) |
|---|---|---|
| Sin falla | 1,89 | — |
| Worker detenido | 2,47 | +0,6 |
| VM congelada, timeout de 5 s | 6,25 | +4,4 |
| VM congelada, timeout de 2 s | 3,32 | +1,4 |
| Disco dañado en un worker (48 rechazos) | 3,81 | +1,9 |

Con 52,1 millones de filas y timeout de 60 s (una corrida), detener un worker sumó 20,8 s y congelar una VM 15,6 s.
Son solo una referencia: sin fallas, el tiempo del clúster varía más que eso entre corridas (116 a 178 s).

![Figura 4: costo de cada falla](../resultados/graficos/E4_1_fallas.png)

<!-- Borrador de Claude (16-dic-2026), por revisar: ver DECLARACION_IA.md -->
**Qué timeout elegir.** El timeout debe ser mayor que la tarea normal más larga, con margen para la variación entre
corridas. Con los datos chicos las tareas duran milisegundos y bastan 2 s: una VM congelada cuesta +1,4 s, contra
+4,4 s con 5 s. Con los datos completos la tarea más larga de E3 duró 18 s, así que 60 s (más de 3 veces) es razonable:
no hubo ninguna reasignación falsa en las 10 corridas de E3. Las dos opciones cumplen el criterio del anteproyecto
(tiempo extra ≤ timeout + la tarea más larga): con los datos completos, +20,8 s y +15,6 s contra 78 s.

Un timeout fijo obliga a elegir entre detectar rápido y no dar por caído a un worker lento. Una mejora sería un timeout
proporcional al tamaño de cada partición, que ya está en el manifiesto, o que el worker avise cada pocos segundos que
sigue trabajando. Así un timeout corto sobre esos avisos detecta una VM congelada sin cortar una tarea larga. Un
falso positivo no rompe el resultado, porque cada tarea se acepta una sola vez; solo gasta tiempo.

## 10. Resultado de salud: atenciones y hospitalizaciones con desfase

**Método.** Se calculó la correlación de Pearson entre las atenciones respiratorias de una semana y las hospitalizaciones
respiratorias de 0 a 4 semanas después. Son 416 semanas completas, con 33,5 millones de atenciones y 574.921
hospitalizaciones. El intervalo de confianza del 95 % sale de un bootstrap por bloques de 8 semanas con 2.000 réplicas,
que respeta el parecido entre semanas vecinas.

![Figura 5: atenciones y hospitalizaciones por semana](../resultados/graficos/S1_1_series.png)

**Resultado principal.** En todo el país la correlación es 0,831 en la misma semana y 0,853 una semana después (IC 95 %:
0,792 a 0,897). Las dos series están muy relacionadas, pero la ventaja de esperar una semana es de solo 0,022 (IC 95 %:
0,004 a 0,041).

![Figura 6: correlación según el desfase y ventaja por región](../resultados/graficos/S1_2_desfase.png)

| Región | Desfase con mayor correlación | Correlación (IC 95 %) | Misma semana |
|---|---|---|---|
| Los Lagos | 1 sem. | 0,872 (0,819 a 0,906) | 0,863 |
| Biobío | 1 sem. | 0,865 (0,815 a 0,908) | 0,847 |
| La Araucanía | 1 sem. | 0,850 (0,792 a 0,896) | 0,840 |
| Ñuble | 1 sem. | 0,836 (0,773 a 0,883) | 0,814 |
| Valparaíso | 1 sem. | 0,817 (0,750 a 0,870) | 0,800 |
| Maule | 1 sem. | 0,817 (0,733 a 0,877) | 0,797 |
| Metropolitana | 3 sem. | 0,800 (0,723 a 0,858) | 0,761 |
| Coquimbo | 1 sem. | 0,796 (0,730 a 0,852) | 0,793 |
| Los Ríos | 1 sem. | 0,765 (0,664 a 0,836) | 0,759 |
| Atacama | 1 sem. | 0,744 (0,667 a 0,798) | 0,725 |
| Aysén | 1 sem. | 0,633 (0,558 a 0,710) | 0,627 |
| Arica y Parinacota | 0 sem. | 0,560 (0,482 a 0,638) | 0,560 |
| Antofagasta | 3 sem. | 0,469 (0,263 a 0,777) | 0,455 |
| O'Higgins | 1 sem. | 0,464 (0,357 a 0,750) | 0,458 |
| Magallanes | 2 sem. | 0,228 (0,104 a 0,568) | 0,200 |
| Tarapacá | 0 sem. | 0,031 (−0,172 a 0,260) | 0,031 |

El mayor valor cae en 1 semana en 11 de las 16 regiones. Sin embargo, la diferencia con la misma semana solo se distingue
de cero en 3: Metropolitana, Ñuble y Maule.

**Comprobaciones:**

| Comprobación | Resultado |
|---|---|
| Correlación por rangos (Spearman), que resiste días atípicos | en ninguna región la semana siguiente supera con claridad a la misma semana |
| Cambios de una semana a otra | el máximo queda en la misma semana en las 16 regiones |
| Solo mayores de 65 años (42 % de las hospitalizaciones) | desfase 0, correlación 0,954 |
| Desfase en días, todo el país | máximo a los 11 días, con una curva casi plana |
| Pandemia (2020-2021) | desfase 0 en el país y en 13 de 16 regiones |
| Simulación sin desfase, solo con la mezcla de edades | máximo en 0: la mezcla de edades no explica el desfase |

**¿Sirve para anticipar?** Se pronosticaron las hospitalizaciones dejando fuera un año cada vez. Al agregar las atenciones
respiratorias, el error a 1 semana baja de 100,6 a 92,0 hospitalizaciones (−8,5 %), y mejora en los 8 años. A 4 semanas la
mejora es de solo 2,9 %. Por región, el error a 1 semana baja en 14 de 16; sube en Tarapacá y O'Higgins.

![Figura 7: error del pronóstico con y sin las atenciones](../resultados/graficos/S1_3_pronostico.png)

En síntesis: las atenciones y las hospitalizaciones suben casi juntas, y las atenciones aportan una anticipación pequeña,
de una semana aproximadamente.

<!-- Borrador de Claude (16-dic-2026), por revisar: ver DECLARACION_IA.md -->
**¿Le sirve a un equipo de gestión de camas?** Como apoyo, no como base. Las atenciones de una semana explican bien
las hospitalizaciones, pero casi al mismo tiempo: la anticipación es de cerca de una semana, y el pronóstico a 1 semana
mejora 8,5 %, a 4 semanas solo 2,9 %. Sirve como señal temprana de que la ola empezó, no para planificar camas con un
mes de anticipación. Además, los datos abiertos del DEIS se publican con atraso; para usarlo en tiempo real, cada
hospital tendría que contar sus propias atenciones.

**¿Por qué el desfase desaparece en la pandemia?** Son hipótesis que este análisis no prueba. En 2020 las atenciones
cayeron de 5,0 a 1,2 millones y las hospitalizaciones por cada 100 atenciones subieron de 1,75 a 2,87: la gente evitó
la urgencia por cuadros leves y llegó cuando ya estaba grave, así que se hospitalizaba en la misma consulta. Además, con
mascarillas y confinamientos casi no hubo ola de influenza, que es la que en invierno trae primero muchas consultas
leves y después las hospitalizaciones.

**Qué más mueve las dos series a la vez.** El invierno y los virus que circulan, las vacaciones de invierno (menos
contagio escolar), la campaña de vacunación de marzo y abril, y la capacidad de camas: si un hospital está lleno, la
hospitalización se posterga o se deriva, y eso puede correr el máximo sin que cambie la demanda. Ninguno de estos
factores se midió.

## 11. Limitaciones

- **Correlación no es causalidad.** Las dos series comparten la estacionalidad del invierno. También pueden moverlas a
  la vez factores que este análisis no mide: las campañas de vacunación contra la influenza, la capacidad de camas de
  cada hospital (si no hay cama, el paciente espera o se deriva) y los cambios en la forma de registrar, como los de la
  pandemia.
- **La hospitalización ocurre al salir de la urgencia.** Para un mismo paciente casi no hay desfase; lo que se mide es el
  comportamiento de los totales.
- **Cifras absolutas.** No están divididas por población, y no todos los establecimientos informan todos los años.
- **El pronóstico es una comprobación, no un modelo para usar.** Para probar cada año se entrena también con años
  posteriores.
- **Tiempos del clúster variables.** El notebook no estaba libre de otros programas, y el speedup varió de 1,28 a 1,78.
- **Fallas con los datos completos.** Se midieron una sola vez, y su costo no se distingue de la variación normal.
- **Un solo equipo físico.** Las VM comparten CPU, disco y memoria, así que no se mide una red real.
- **Asistente con IA.** Acertó 45 de 49 preguntas, pero sus instrucciones se ajustaron con ellas; con 12 preguntas nuevas
  acertó 10, y se equivoca de región con ciudades que no están en sus instrucciones. Al acortar sus instrucciones a la
  mitad, cada respuesta pasó de 66 a 35 s (mediana), con un acierto similar (55 de 61, antes 54). Después de esa medición se corrigió el cálculo del desfase y se agregaron avisos. El programa verifica los números de cada respuesta, no las interpretaciones que el modelo agrega.

## 12. Conclusiones

<!-- Borrador de Claude (16-dic-2026), por revisar: ver DECLARACION_IA.md -->
**Respuesta a la pregunta de salud.** Sí, pero muy poco: el aumento de atenciones respiratorias anticipa las
hospitalizaciones respiratorias en cerca de una semana, con una ventaja pequeña que solo se distingue con claridad en
Metropolitana, Ñuble y Maule. En la práctica, las dos suben casi al mismo tiempo.

**Objetivos del anteproyecto.**

| Objetivo o meta | Resultado |
|---|---|
| 1. Particiones verificables | Cumplido: 128 particiones, 52.101.108 filas, suma exacta en 8 de 8 años |
| 2. Lago en MinIO con Parquet | Cumplido: 275 objetos verificados por SHA-256 |
| 3. Motor propio con reasignación, comparado con Spark y DuckDB | Cumplido con los 52,1 M de filas desde MinIO |
| 4. Correlación con desfase e IC por región | Cumplido en las 16 regiones |
| Correctitud | 100 %: todas las corridas idénticas a la referencia |
| Speedup ≥ 1,5 con 2 workers | 1,60 (mediana de 5); el IC 95 % va de 1,31 a 1,87, así que no está asegurado en cada corrida |
| Tolerancia a fallas | 100 % de consultas completas y correctas; tiempo extra dentro del límite |

Además se agregó un panel web y un asistente con IA local que consulta el lago en español. El nodo3 quedó fuera, como
estaba previsto si había atraso.

**Qué se haría distinto.** Medir en un equipo sin otros programas abiertos y con más repeticiones, para acotar el
speedup. Hacer que los workers lean Parquet con una biblioteca eficiente, para acortar la distancia con DuckDB. Repetir
5 veces las fallas con los datos completos. Y dividir las cifras por población y cruzarlas con la ocupación de camas,
para separar la demanda de la capacidad.

## 13. Referencias, declaración de IA y anexos

- DEIS, Ministerio de Salud de Chile. *Datos abiertos: Atenciones de Urgencia y Egresos Hospitalarios*.
  https://deis.minsal.cl (sección «Datos Abiertos»; archivos descargados el 26-nov-2026 desde
  https://repositoriodeis.minsal.cl, con su SHA-256 en `datos/FUENTES.md`).
- Dean, J. y Ghemawat, S. (2004). *MapReduce: Simplified Data Processing on Large Clusters*. OSDI.
- Kleppmann, M. (2017). *Designing Data-Intensive Applications*. O'Reilly.
- Künsch, H. R. (1989). *The Jackknife and the Bootstrap for General Stationary Observations*. Annals of Statistics.
- Qwen Team (2025). *Qwen3 Technical Report*. arXiv:2505.09388.
- Documentación consultada entre noviembre y diciembre de 2026: MinIO (https://min.io/docs), Apache Spark
  (https://spark.apache.org/docs), DuckDB (https://duckdb.org/docs), QEMU (https://www.qemu.org/docs) y Ollama
  (https://github.com/ollama/ollama/tree/main/docs).

Declaración de uso de IA: `DECLARACION_IA.md`. Decisiones del proyecto: `DECISIONES.md`. Registros de las corridas:
`evidencias/`. Todo en https://github.com/Channels05/lago-urgencias.

**Anexo A. Las tres VM del clúster encendidas a la vez.** Captura tomada desde el monitor de QEMU con
`cluster/capturar_evidencia.py`; bajo cada nombre van el proceso QEMU en Windows, su hora de inicio y la memoria que usa.

![Figura A1: pantallas de nodo0, nodo1 y nodo2 capturadas al mismo tiempo](../evidencias/D_tres_vm.png)
