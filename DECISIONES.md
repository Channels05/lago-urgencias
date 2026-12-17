# Decisiones del proyecto (las toma y justifica Felipe)

El plan era llenar los «Por qué» antes de medir, pero se escribieron al final, el 14-dic-2026, cuando ya se conocían los
resultados. El de D1 sale de las respuestas de Felipe. Los de D2 a D12 los redactó Claude, a pedido de Felipe, a partir de
las mediciones y los registros del proyecto. Felipe debe revisarlos, cambiar lo que no comparta y quitar la marca
«borrador de Claude, por revisar» de cada uno que haga suyo.

---

### D1 — Período de análisis
- **Elegido por Felipe (26-nov-2026): 2018-2025**, ocho inviernos con la pandemia (2020-2021) como contraste.
- **Disponibilidad (DEIS, 26-nov-2026):** egresos de 2001 a 2025 y urgencias de 2008 a 2026 (2026 se actualiza a diario). Los egresos de 2026 no están publicados.
- **Propuesta original:** el período en que urgencias y egresos se solapan.
- **Alternativas:** solo urgencias 2024-2026, o años anteriores de ambas bases (p. ej. 2019-2023).
- Por qué: Elegí 2018-2025 porque en esos años los códigos de causa significan lo mismo y puedo comparar un año con
  otro. Dejé la pandemia porque muestra cómo cambió el uso de las urgencias en una situación distinta: llegó mucha
  menos gente, pero una parte mayor terminó hospitalizada. Creo que influyeron las medidas que se tomaron, aunque mis
  datos no lo prueban. (14-dic-2026)

### D2 — Volumen de datos
- **Propuesta:** usar la base cruda de urgencias por establecimiento (millones de filas), no el CSV agregado de 46 MB.
- **Contexto:** con 449.806 filas Pandas tarda segundos, y el clúster va a perder por el overhead (Guía 2: ~10 ms por tarea).
- **Cómo quedó:** La base cruda: 52.101.108 filas en 128 particiones, 2018-2025.
- Por qué (borrador de Claude, por revisar): Con el CSV agregado solo había 2024-2026, que no alcanza para comparar
  inviernos ni la pandemia (D1), y la consulta en el clúster duraba 1,9 s: casi no se notaba el reparto del trabajo.
  Con la base cruda dura unos 155 s y se ven la carga de cada worker y las fallas. No fue porque hiciera falta
  distribuir: DuckDB resuelve lo mismo en menos de 1 s en un solo equipo. El clúster es para estudiar cómo se reparte
  el trabajo, no para ganar en velocidad.

### D3 — Formato de las particiones
- **Propuesta:** CSV comprimido (`.csv.gz`): los workers Alpine lo leen sin dependencias.
- **Alternativa:** Parquet (más compacto y rápido, pero necesita pyarrow en las VM de 256 MB). Se compara en E1.
- **Cómo quedó:** `csv.gz` para los workers y Parquet para DuckDB, Pandas, Spark y la IA. El lago
  guarda los dos.
- Por qué (borrador de Claude, por revisar): Los workers usan solo la biblioteca estándar de Python, que lee csv.gz
  pero no Parquet; instalar pyarrow en VM de 256 MB habría sido pesado y no se probó. En E1, csv.gz ocupó 21 veces
  menos que el CSV y leerlo en la VM costó 21 % más de tiempo. Parquet es mejor donde se puede leer: 48 veces más
  chico que el CSV, y DuckDB demora 0,015 s contra 0,64 s. El precio es guardar los datos dos veces (270 MB y 125 MB).

### D4 — Workers y réplica
- **Propuesta:** 2 workers con réplica 2 (cada worker tiene todas las particiones) o 3 workers con réplica 2.
- **Contexto:** sin réplica, si un worker cae no hay a quién reasignar sin mover datos. Un nodo3 ocupa más disco y RAM.
- **Cómo quedó:** 2 workers y 1 coordinador. Con MinIO ya no hay réplica en los workers: cualquiera
  descarga cualquier partición (D12).
- Por qué (borrador de Claude, por revisar): Dos workers son el mínimo para medir speedup y para que, si uno cae, el
  otro tome sus tareas. Un tercero compartiría los mismos 4 núcleos del notebook: con dos, cada worker ya baja de 210
  mil a 168 mil filas por segundo, así que probablemente aportaría poco; no se midió. Lo que se pierde es que MinIO
  queda como punto único de falla: si se cae, ningún worker puede leer.

### D5 — Granularidad de las particiones
- **Propuesta:** `region-anio` (≈50 archivos) como principal. `region` y `region-semana` como comparación en E2.
- **Dato:** `region-semana` generó 2.444 archivos y tardó 11 veces más en particionar que `region`.
- **Cómo quedó:** `region-anio`: 49 archivos con los datos chicos y 128 con los completos.
- Por qué (borrador de Claude, por revisar): En E2, `region` y `region-anio` rindieron igual (speedup 1,64 y 1,63). Se
  eligió `region-anio` porque da tareas más chicas, así que al fallar un worker se repite menos trabajo, y permite
  leer solo algunos años. `region-semana` se descartó: con 2.444 archivos, coordinar cada tarea cuesta unos 5 ms, más
  que calcularla, y resultó 4 veces más lento que un solo nodo.

### D6 — Repeticiones y timeout
- **Propuesta:** 5 repeticiones por caso; timeout por tarea de 5 s antes de reasignar.
- **Contexto:** en la Guía 2 un worker congelado se detectaba recién al timeout (5 s); uno detenido, en 0,6 s.
- **Cómo quedó:** 5 repeticiones. Timeout de 5 s con los datos chicos y de 60 s con los completos
  desde MinIO.
- Por qué (borrador de Claude, por revisar): Una sola corrida engaña: el speedup dio 1,30 con una corrida y 1,60 con
  la mediana de cinco. Cinco permiten informar mediana, mínimo y máximo sin que la serie dure demasiado (unos 35
  minutos en E3). El timeout debe superar lo que demora la tarea más larga. Con los datos chicos bastan 5 s, y 2 s
  detectan antes una VM congelada (+1,4 s contra +4,4 s), pero con más riesgo de dar por caído a un worker lento. Con
  los datos completos una partición grande demora más de 5 s, por eso se subió a 60 s (la más larga de E3 duró 18 s).

### D7 — Definición de «respiratorio»
- **Propuesta:** urgencias con `categoria = Respiratoria` y egresos con diagnóstico principal CIE-10 J00-J99.
- **Alternativa:** solo influenza y neumonía (J09-J18) o solo bronquiolitis en menores de 5 (J21).
- **Cómo quedó:** Causa 2 de urgencias (todas las respiratorias) y causa 7 (hospitalizaciones
  respiratorias desde urgencia). Los egresos J00-J99 quedaron solo para totales anuales.
- Por qué (borrador de Claude, por revisar): La pregunta es sobre la presión respiratoria completa en la urgencia, no
  sobre una enfermedad. La causa 2 y la 7 usan el mismo criterio para atenciones y hospitalizaciones, y sus códigos
  significan lo mismo en los 8 años. La desventaja es que mezcla cuadros leves, como un resfrío, con graves, como una
  neumonía. Las causas más específicas se pueden consultar con la IA, pero no son la medida principal.

### D8 — Desfase máximo
- **Propuesta:** de 0 a 4 semanas.
- **Cómo quedó:** De 0 a 4 semanas, con un control en días.
- Por qué (borrador de Claude, por revisar): Un aviso sirve si llega con días o pocas semanas de anticipación, y con
  desfases más largos las dos series se parecen solo porque comparten el invierno. El resultado muestra que el rango
  alcanzó: la correlación del país sube a 0,853 en 1 y 2 semanas y baja a 0,814 en 4, y en ninguna región el máximo
  cae en la semana 4. El control en días también dio un máximo dentro del rango, a los 11 días.

### D9 — Pregunta de salud (nueva, 26-nov-2026)
- **Problema:** los egresos abiertos del DEIS solo traen el año, así que no se puede medir el desfase en semanas
  entre urgencias y egresos.
- **Propuesta:** *¿el aumento de atenciones respiratorias en urgencia (causa 2) anticipa las hospitalizaciones
  respiratorias desde urgencia (causa 7) en las semanas siguientes, región por región, 2018-2025?*
  (La espera de cama, causas 27-28, viene siempre en 0 en los datos abiertos y se descartó.)
- **Dato para pensar:** por cada 100 atenciones respiratorias hay entre 1,4 y 1,8 hospitalizaciones respiratorias,
  pero en 2020-2021 fueron 2,9: llegaron menos consultas y más graves. Ambas series salen de
  la base de urgencias, por día y establecimiento. Los egresos anuales se usan para validar
  (¿las regiones con más hospitalizaciones desde urgencia tienen más egresos respiratorios en el año?).
- **Alternativa:** pedir al DEIS los egresos con fecha (por Ley de Transparencia; toma semanas), o quedarse con una
  comparación anual.
- **Cómo quedó:** La pregunta propuesta, con las causas 2 y 7.
- Por qué (borrador de Claude, por revisar): Los egresos abiertos solo traen el año, y sin fecha no se puede medir un
  desfase en semanas. La base de urgencias sí trae, por día y establecimiento, las atenciones y las hospitalizaciones.
  Pedir los egresos con fecha habría tomado semanas, sin seguridad de recibirlos. El costo es que la pregunta cambia:
  se miden hospitalizaciones que salen de la urgencia, no todas las del hospital. Respuesta obtenida: suben casi
  juntas, con una anticipación débil de alrededor de una semana.

### D10 — IA local en el proyecto (nueva, 07-dic-2026)
- **Pedido de Felipe:** que el proyecto tenga una IA local y que las tareas se puedan hacer a través de ella.
- **Propuesta (aceptada el 07-dic-2026):** un asistente del lago (`ia/asistente.py`). La IA traduce la pregunta a una
  consulta de un **menú cerrado** (`ia/consultas_lago.py`), el programa la valida y la ejecuta, y la IA redacta la
  respuesta; se comprueba que cada cifra del texto esté en el resultado.
- **Alternativa:** que la IA escriba SQL libre. Más flexible, pero un modelo chico se equivoca seguido y es más
  difícil de medir y de acotar (podría leer o calcular cualquier cosa).
- **Límite conocido:** la verificación detecta cifras inventadas, no cifras reales mal usadas (en una prueba el modelo
  escribió «415 semanas de anticipación» usando el número de semanas analizadas).
- **Cómo quedó:** Asistente en modo agente: la IA decide qué consultar, con hasta 3 consultas de un
  menú cerrado, y redacta. El programa valida las consultas y revisa los números.
- Por qué (borrador de Claude, por revisar): La IA permite consultar el lago en español, sin saber SQL, y al ser local
  no depende de internet ni de un servicio pagado. El menú cerrado evita que un modelo chico invente una consulta, y
  hace posible medir si acierta. Se pasó al modo agente para que respondiera por sí misma: con 12 preguntas nuevas
  acertó 10, contra 8 del modo anterior, pero demora el doble. Límite: se verifican los números, no las frases, y a
  veces agrega consejos que los datos no respaldan.

### D11 — Modelo de lenguaje
- **Propuesta:** `qwen3:4b` en Ollama 0.40.21, solo CPU (2,5 GB; licencia Apache 2.0). Cabe en los 7,7 GB que
  Docker tiene asignados junto con MinIO.
- **Alternativas:** `qwen3:1.7b` (más rápido, probablemente menos preciso) o un modelo de 7-8 B (más preciso, pero
  lento sin GPU y justo de memoria). Se pueden comparar con el mismo evaluador (`ia/evaluar.py --modelo ...`).
- **Dato:** Qwen3 «razona en voz alta» aunque se le pida no hacerlo; forzar la salida a JSON lo evita y bajó la
  redacción de ~225 s a ~20 s.
- **Cómo quedó:** `qwen3:4b`, sin GPU.
- Por qué (borrador de Claude, por revisar): Cabe en la memoria de Docker junto con MinIO (2,5 GB de 7,7 GB), tiene
  licencia abierta y acertó 45 de 49 preguntas (10 de 12 nuevas). El costo es la lentitud, unos 35 s por pregunta
  después de acortar sus instrucciones (antes ~1 minuto), y que se
  equivoca con ciudades que no están en sus instrucciones. No se comparó con otros modelos, así que no se puede decir
  que sea el mejor, solo que alcanza para este uso.

### D12 — Cómo leen los workers desde MinIO (nueva, 07-dic-2026)
- **Propuesta (implementada):** por tarea, con URLs GET prefirmadas que genera el anfitrión (vencen en 24 h). La VM
  descarga la partición, verifica tamaño y SHA-256, la procesa y la borra. Las VM nunca tienen la clave de MinIO.
- **Alternativas:** copiar las particiones a cada VM (lo de antes: réplica en disco, ~270 MB por nodo en C) o darle a
  cada worker una clave de solo lectura y firmar en la VM.
- **Costo medido:** ~3 s de descarga por worker en una consulta de ~160 s.
- **Timeout:** en modo MinIO se usa 60 s por tarea (con 5 s, una partición de 2 M filas se daba por caída).
- **Cómo quedó:** URL prefirmadas de solo lectura, que vencen en 24 horas.
- Por qué (borrador de Claude, por revisar): Las VM nunca reciben la clave de MinIO: si alguien entra a una, solo
  puede leer las particiones cuyas URL tenga, hasta que venzan. Además los datos no se copian a cada worker, y
  cualquiera puede tomar cualquier tarea. Descargar cuesta pocos segundos por worker (2 a 5 s en una consulta de más
  de 100 s). La desventaja es que hay que renovar las URL cada 24 horas y que todo depende de que MinIO esté
  encendido.

