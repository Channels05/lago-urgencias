// Genera docs/presentacion_final.pptx: 6 diapositivas para acompañar la demo en vivo del panel.
// Uso (con pptxgenjs instalado):  node herramientas/generar_presentacion.js
// Cifras: informe/informe_proyecto.md, resultados/E3_speedup.md y resultados/salud/RESUMEN.md (revisadas el 17-12-2026).
const path = require("path");
const pptxgen = require("pptxgenjs");

const RAIZ = path.resolve(__dirname, "..");
const SALIDA = path.join(RAIZ, "docs", "presentacion_final.pptx");
const APLICAR_TEMA = process.env.APLICAR_TEMA;   // ruta a apply_theme.js del skill pptx (opcional)

const THEME = {
  name: "Lago de urgencias",
  headFontFace: "Calibri",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1B2430", lt1: "FFFFFF", dk2: "0E2A3B", lt2: "EEF4F6",
    accent1: "1F7A8C", accent2: "E4572E", accent3: "9CC7D1", accent4: "F2A541",
    accent5: "5B6C79", accent6: "D5E8ED", hlink: "1F7A8C", folHlink: "5B6C79",
  },
};

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";                         // 13,333 × 7,5 pulgadas
pres.author = "Felipe Canales Huerta";
pres.title = "Proyecto final INFB6074: lago de urgencias";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
const W = 13.333;

// ---------- layouts ----------
pres.defineSlideMaster({
  title: "OSCURO",
  background: { color: C.text2 },
  objects: [],
  placeholders: [],
});
pres.defineSlideMaster({
  title: "PORTADA",
  background: { color: C.text2 },
  objects: [],
  slideNumber: undefined,
});
pres.defineSlideMaster({
  title: "CONTENIDO",
  background: { color: C.background1 },
  objects: [
    { text: { text: "Lago de urgencias · INFB6074 · UTEM",
              options: { x: 0.6, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: C.accent5, margin: 0 } } },
  ],
  slideNumber: { x: 12.3, y: 7.0, w: 0.45, h: 0.3, fontSize: 10, color: C.accent5, align: "right" },
});

function titulo(slide, texto, oscuro = false) {
  slide.addText(texto, { x: 0.6, y: 0.4, w: W - 1.2, h: 0.9, fontSize: 34, bold: true, margin: 0,
                         color: oscuro ? C.background1 : C.text2, isTextBox: true, objectName: "Título" });
}
function caja(slide, x, y, w, h, fill, line, nombre) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill },
                 line: { color: line, width: 1 }, objectName: nombre });
}
function flecha(slide, x, y, w, h, nombre) {
  slide.addShape(pres.shapes.LINE, { x, y, w, h, line: { color: C.accent5, width: 1.5, endArrowType: "triangle" },
                 objectName: nombre });
}
function linea(slide, x, y, w, h, nombre) {
  slide.addShape(pres.shapes.LINE, { x, y, w, h, line: { color: C.accent5, width: 1.5 }, objectName: nombre });
}
function cifra(slide, x, y, w, numero, etiqueta, colorNum, colorEtq, tam = 48) {
  slide.addText([
    { text: numero, options: { fontSize: tam, bold: true, color: colorNum, breakLine: true } },
    { text: etiqueta, options: { fontSize: 14, color: colorEtq } },
  ], { x, y, w, h: 1.5, margin: 0, valign: "top", isTextBox: true, objectName: "Cifra " + numero });
}

// ---------- 1. Portada ----------
pres.addSection({ title: "Inicio" });
let s = pres.addSlide({ masterName: "PORTADA", sectionTitle: "Inicio" });
s.addText("¿Las urgencias respiratorias anticipan las hospitalizaciones?", {
  x: 0.8, y: 1.3, w: 11.7, h: 1.9, fontSize: 44, bold: true, color: C.background1, margin: 0, valign: "bottom",
  isTextBox: true, objectName: "Título" });
s.addText("Un data lake distribuido sobre QEMU", {
  x: 0.8, y: 3.35, w: 11.7, h: 0.6, fontSize: 24, color: C.accent3, margin: 0, isTextBox: true, objectName: "Subtítulo" });
s.addText("Felipe Canales Huerta · Infraestructura para Ciencia de Datos (INFB6074) · UTEM · 2026", {
  x: 0.8, y: 4.0, w: 11.7, h: 0.45, fontSize: 16, color: C.background1, margin: 0, isTextBox: true, objectName: "Autor" });
[["52,1 M", "filas de atenciones de urgencia (DEIS)"], ["16", "regiones de Chile"], ["2018–2025", "8 años de datos abiertos"]]
  .forEach(([n, e], i) => cifra(s, 0.8 + i * 4.0, 5.2, 3.6, n, e, C.accent4, C.background1, 40));
s.addNotes("Cada invierno las urgencias se llenan por enfermedades respiratorias y después faltan camas. Mi pregunta: " +
  "¿las consultas respiratorias en urgencia anticipan las hospitalizaciones de las semanas siguientes? Usé los datos " +
  "abiertos del DEIS de 2018 a 2025: 52,1 millones de filas de las 16 regiones. Tres partes: lago en MinIO, MapReduce " +
  "propio en tres máquinas virtuales e IA local en español.");

// ---------- 2. Arquitectura ----------
pres.addSection({ title: "Proyecto" });
s = pres.addSlide({ masterName: "CONTENIDO", sectionTitle: "Proyecto" });
titulo(s, "Del dato público al análisis: tres capas");
const fila1 = [
  ["Datos abiertos DEIS", "8 archivos anuales, 9,4 GB", C.background2, C.accent3, C.text2],
  ["Preparación (Python)", "128 particiones región × año, cada una con firma, filas y suma", C.background2, C.accent3, C.text2],
  ["MinIO: el lago", "originales, csv.gz y Parquet: 275 archivos", C.accent1, C.accent1, C.background1],
];
fila1.forEach(([t, d, fill, line, col], i) => {
  const x = 0.6 + i * 4.15;
  caja(s, x, 1.65, 3.75, 1.25, fill, line, "Caja " + t);
  s.addText([{ text: t, options: { fontSize: 18, bold: true, color: col, breakLine: true } },
             { text: d, options: { fontSize: 14, color: col } }],
            { x: x + 0.2, y: 1.7, w: 3.35, h: 1.15, margin: 0, valign: "middle", isTextBox: true, objectName: "Texto " + t });
  if (i < 2) flecha(s, x + 3.78, 2.275, 0.34, 0, "Flecha " + i);
});
// bus desde MinIO hacia los tres consumidores
linea(s, 10.775, 2.9, 0, 0.55, "Bus vertical");
linea(s, 2.475, 3.45, 8.3, 0, "Bus horizontal");
const fila2 = [
  ["Clúster propio (QEMU)", "nodo0 coordina; nodo1 y nodo2 procesan. MapReduce con reasignación"],
  ["DuckDB · Pandas · Spark", "la misma consulta en un solo equipo: verificar y comparar"],
  ["Asistente con IA local", "Ollama, qwen3:4b, sin internet: elige consultas y se verifican sus cifras"],
];
fila2.forEach(([t, d], i) => {
  const x = 0.6 + i * 4.15;
  flecha(s, x + 1.875, 3.45, 0, 0.5, "Flecha abajo " + i);
  caja(s, x, 4.0, 3.75, 1.55, C.background1, C.accent1, "Caja " + t);
  s.addText([{ text: t, options: { fontSize: 18, bold: true, color: C.text2, breakLine: true } },
             { text: d, options: { fontSize: 14, color: C.text1 } }],
            { x: x + 0.2, y: 4.05, w: 3.35, h: 1.45, margin: 0, valign: "middle", isTextBox: true, objectName: "Texto " + t });
});
caja(s, 0.6, 5.9, 12.05, 0.75, C.background2, C.background2, "Caja panel");
s.addText([{ text: "Panel web local (127.0.0.1:8050): ", options: { bold: true, color: C.text2 } },
           { text: "verificar el lago, explorar datos, correr el clúster, provocar fallas y preguntar a la IA",
             options: { color: C.text1 } }],
          { x: 0.85, y: 5.9, w: 11.6, h: 0.75, fontSize: 16, margin: 0, valign: "middle", isTextBox: true, objectName: "Texto panel" });
s.addNotes("El original se guarda tal cual; desde él se generan csv.gz para las máquinas virtuales y Parquet para los " +
  "demás motores. 128 particiones, cada una con su firma SHA-256. Demo: sección 1, Verificar integridad (275 de 275).");

// ---------- 3. Resultado de salud ----------
s = pres.addSlide({ masterName: "CONTENIDO", sectionTitle: "Proyecto" });
titulo(s, "Sí, pero muy poco: suben casi al mismo tiempo");
s.addImage({ path: path.join(RAIZ, "resultados", "graficos", "S1_2_desfase.png"), x: 0.6, y: 1.55, w: 7.6, h: 4.145,
             altText: "Correlación entre atenciones y hospitalizaciones respiratorias según el desfase, y ventaja por región",
             objectName: "Gráfico desfase" });
s.addText("Correlación de Pearson, 416 semanas; IC 95 % por bootstrap por bloques", {
  x: 0.6, y: 5.8, w: 7.6, h: 0.35, fontSize: 11, color: C.accent5, margin: 0, isTextBox: true, objectName: "Fuente" });
cifra(s, 8.7, 1.6, 4.0, "0,83 → 0,85", "correlación en la misma semana y una semana después", C.accent1, C.text1, 40);
cifra(s, 8.7, 3.25, 4.0, "3 de 16", "regiones donde la ventaja es clara: Metropolitana, Ñuble y Maule", C.accent2, C.text1, 40);
cifra(s, 8.7, 4.9, 4.0, "−8,5 %", "error al pronosticar la semana siguiente si se suman las atenciones", C.accent1, C.text1, 40);
s.addNotes("La correlación es 0,83 en la misma semana y 0,85 una semana después: hay anticipación, pero débil. " +
  "Sirve como señal temprana de que empezó la ola, no para planificar camas con un mes. En la pandemia las atenciones " +
  "respiratorias bajaron de 5,0 a 1,2 millones, pero de cada 100 se hospitalizaron 2,87 (1,75 en 2019). " +
  "Demo: sección 2, atenciones respiratorias y luego hospitalizaciones.");

// ---------- 4. Clúster y tolerancia a fallas ----------
s = pres.addSlide({ masterName: "CONTENIDO", sectionTitle: "Proyecto" });
titulo(s, "El resultado sigue correcto aunque se caiga una máquina");
const pasos = [
  "El coordinador (nodo0) arma una tarea por partición: 128",
  "Cada worker libre pide la siguiente tarea (pull)",
  "La descarga con un enlace que vence en 24 h y revisa su firma",
  "La procesa (map), devuelve el parcial y borra el archivo",
  "El coordinador valida y suma los parciales (reduce)",
];
pasos.forEach((p, i) => {
  const y = 1.6 + i * 0.95;
  s.addShape(pres.shapes.OVAL, { x: 0.6, y, w: 0.6, h: 0.6, fill: { color: C.accent1 }, line: { color: C.accent1 },
                                 objectName: "Círculo " + (i + 1) });
  s.addText(String(i + 1), { x: 0.6, y, w: 0.6, h: 0.6, fontSize: 18, bold: true, color: C.background1, align: "center",
                             valign: "middle", margin: 0, isTextBox: true, objectName: "Número " + (i + 1) });
  s.addText(p, { x: 1.4, y, w: 5.6, h: 0.6, fontSize: 16, color: C.text1, valign: "middle", margin: 0, isTextBox: true,
                 objectName: "Paso " + (i + 1) });
});
caja(s, 7.5, 1.6, 5.2, 2.45, C.background2, C.background2, "Caja falla");
s.addText([
  { text: "Si se cae un worker", options: { fontSize: 20, bold: true, color: C.accent2, breakLine: true } },
  { text: "Su tarea pasa al otro worker", options: { bullet: true, breakLine: true } },
  { text: "Una respuesta atrasada se descarta: nada se cuenta dos veces", options: { bullet: true, breakLine: true } },
  { text: "Si falta una tarea, el resultado es INCOMPLETO, nunca una suma parcial", options: { bullet: true } },
], { x: 7.8, y: 1.75, w: 4.7, h: 2.2, fontSize: 16, color: C.text1, margin: 0, valign: "top", paraSpaceAfter: 6,
     isTextBox: true, objectName: "Texto falla" });
cifra(s, 7.5, 4.45, 2.4, "100 %", "consultas completas e idénticas a la referencia", C.accent1, C.text1, 40);
cifra(s, 10.3, 4.45, 2.4, "60 s", "timeout por tarea; la más larga duró 18 s", C.accent1, C.text1, 40);
s.addNotes("Cada worker recibe un enlace prefirmado: las máquinas nunca tienen la clave del lago. Demo: sección 3, " +
  "Correr (verde: mismo resultado que DuckDB) y luego Provocar falla: se apaga nodo2 a la mitad, su tarea se " +
  "reasigna y el resultado vuelve a ser idéntico.");

// ---------- 5. ¿Conviene repartir? ----------
s = pres.addSlide({ masterName: "CONTENIDO", sectionTitle: "Proyecto" });
titulo(s, "Repartir funciona, pero aquí basta un solo equipo");
cifra(s, 0.6, 1.7, 4.2, "1,60×", "más rápido con 2 workers que con 1 (meta del anteproyecto: 1,5)", C.accent1, C.text1, 60);
s.addText("248 s → 155 s, mediana de 5 parejas de corridas; el speedup varió de 1,28 a 1,78", {
  x: 0.6, y: 3.55, w: 4.2, h: 0.9, fontSize: 14, color: C.accent5, margin: 0, isTextBox: true, objectName: "Detalle speedup" });
caja(s, 0.6, 4.75, 4.2, 1.85, C.background2, C.background2, "Caja por qué");
s.addText([
  { text: "¿Por qué DuckDB gana?", options: { bold: true, color: C.text2, breakLine: true } },
  { text: "Lee solo las columnas que usa, en código compilado y con 8 hilos. Mis workers leen fila por fila con Python y un procesador, y comparten el notebook.",
    options: { color: C.text1 } },
], { x: 0.8, y: 4.85, w: 3.8, h: 1.65, fontSize: 14, margin: 0, valign: "top", isTextBox: true, objectName: "Texto por qué" });
s.addChart(pres.charts.BAR, [{
  name: "Mediana (s)",
  labels: ["Clúster, 1 worker: 248 s", "Clúster, 2 workers: 155 s", "Spark local: 3,02 s", "Pandas: 1,51 s",
           "DuckDB desde MinIO: 0,92 s", "DuckDB local: 0,29 s"],
  values: [248.0, 155.4, 3.02, 1.51, 0.92, 0.29],
}], {
  x: 5.3, y: 1.55, w: 7.4, h: 5.1, barDir: "bar", objectName: "Gráfico motores",
  showTitle: true, title: "Misma consulta, 52,1 M filas (segundos, escala logarítmica)", titleFontSize: 14,
  titleColor: THEME.colors.dk2, titleFontFace: "+mn-lt",
  valAxisLogScaleBase: 10, valAxisMinVal: 0.1, valAxisMaxVal: 1000,
  showValue: false, valAxisCrossesAt: 0.1,   // las barras parten en 0,1: con escala log el eje cruza en 1 por defecto
  chartColors: [THEME.colors.accent1], showLegend: false, barGapWidthPct: 60,
  catAxisLabelColor: THEME.colors.dk1, catAxisLabelFontSize: 13, catAxisLabelFontFace: "+mn-lt",
  valAxisLabelColor: THEME.colors.accent5, valAxisLabelFontSize: 11, valAxisLabelFontFace: "+mn-lt",
  valGridLine: { color: "D9E3E7", size: 0.75 }, catGridLine: { style: "none" },
});
s.addNotes("Con dos workers el clúster es 1,60 veces más rápido; lo repetí 5 veces porque una sola corrida había dado " +
  "1,30. Pero DuckDB hace lo mismo en 0,3 s. No es por repartir: es cómo procesa cada nodo. Distribuir conviene " +
  "cuando los datos no caben en un equipo. Demo: sección 4, Correr DuckDB.");

// ---------- 6. Cierre ----------
pres.addSection({ title: "Cierre" });
s = pres.addSlide({ masterName: "OSCURO", sectionTitle: "Cierre" });
titulo(s, "Tres ideas para llevarse", true);
const ideas = [
  ["1", "Las consultas respiratorias anticipan las hospitalizaciones, pero muy poco: cerca de una semana"],
  ["2", "El lago está verificado y el resultado es correcto aunque se caiga una máquina"],
  ["3", "Repartir el trabajo tiene un costo: solo conviene cuando un equipo no alcanza"],
];
ideas.forEach(([n, t], i) => {
  const x = 0.6 + i * 4.1;
  caja(s, x, 1.7, 3.85, 2.9, C.accent1, C.accent1, "Idea " + n);
  s.addText(n, { x: x + 0.3, y: 1.85, w: 1, h: 0.8, fontSize: 40, bold: true, color: C.accent4, margin: 0,
                 isTextBox: true, objectName: "Número idea " + n });
  s.addText(t, { x: x + 0.3, y: 2.7, w: 3.25, h: 1.75, fontSize: 18, color: C.background1, margin: 0, valign: "top",
                 isTextBox: true, objectName: "Texto idea " + n });
});
s.addText([
  { text: "Límites: ", options: { bold: true, color: C.accent4 } },
  { text: "un solo notebook · cifras totales, no pacientes · sin dividir por población · una correlación no prueba causa",
    options: { color: C.background1 } },
], { x: 0.6, y: 5.0, w: 12.1, h: 0.6, fontSize: 16, margin: 0, isTextBox: true, objectName: "Límites" });
s.addText("Gracias · ¿Preguntas?", { x: 0.6, y: 5.95, w: 12.1, h: 0.8, fontSize: 28, bold: true, color: C.accent3,
                                      margin: 0, isTextBox: true, objectName: "Gracias" });
s.addNotes("Tres ideas: anticipan poco; resultado correcto aunque se caiga una máquina; repartir solo conviene cuando " +
  "un equipo no alcanza. La IA (sección 5) acertó 45 de 49 preguntas y 10 de 12 nuevas; no calcula, elige consultas y " +
  "se verifican sus cifras. Uso de IA declarado en DECLARACION_IA.md.");

(async () => {
  await pres.writeFile({ fileName: SALIDA });
  if (APLICAR_TEMA) {
    const { applyTheme } = require(APLICAR_TEMA);
    await applyTheme(SALIDA, THEME);
  }
  console.log("Presentación guardada en " + SALIDA);
})();
