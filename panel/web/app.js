"use strict";
/* Panel del lago de urgencias. Sin bibliotecas: los gráficos son SVG hechos a mano.
   Todo texto que viene del servidor se inserta con textContent (nunca innerHTML). */

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const fmt = (n, d = 0) => new Intl.NumberFormat("es-CL", { minimumFractionDigits: d, maximumFractionDigits: d }).format(n);
const SVGNS = "http://www.w3.org/2000/svg";

function compacto(n) {
  if (n >= 1e6) return fmt(n / 1e6, n % 1e6 ? 1 : 0) + " M";
  if (n >= 1e4) return fmt(n / 1e3, 0) + " mil";
  if (n > 0 && n < 1) return fmt(n, 2);
  return fmt(n);
}
const fecha = iso => iso.split("-").reverse().join("-");
const segundos = v => fmt(v, v < 10 ? 2 : 1) + " s";

function h(tag, attrs = {}, ...hijos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") e.className = v; else if (k === "style") e.style.cssText = v; else e.setAttribute(k, v);
  }
  for (const c of hijos.flat()) if (c != null) e.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return e;
}
function s(tag, attrs = {}, padre, texto) {
  const e = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (texto != null) e.textContent = texto;
  if (padre) padre.append(e);
  return e;
}
async function api(url, opciones) {
  const r = await fetch(url, opciones);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.detail || r.statusText);
  return j;
}

/* ---------- tooltip ---------- */
const tip = $("#tooltip");
function mostrarTip(x, y, valor, etiqueta) {
  tip.replaceChildren(h("strong", {}, valor), h("span", {}, etiqueta));
  tip.hidden = false;
  const r = tip.getBoundingClientRect();
  let left = x + 14, top = y + 14;
  if (left + r.width > innerWidth - 8) left = x - r.width - 14;
  if (top + r.height > innerHeight - 8) top = y - r.height - 14;
  tip.style.left = Math.max(8, left) + "px";
  tip.style.top = Math.max(8, top) + "px";
}
const ocultarTip = () => { tip.hidden = true; };

/* ---------- gráficos ---------- */
const DIBUJOS = new Map();          // contenedor -> función que lo redibuja (al cambiar de pestaña o de tamaño)
function registrar(cont, fn) { DIBUJOS.set(cont, fn); fn(); }
function redibujarTodo() { for (const [c, fn] of DIBUJOS) { if (!c.isConnected) DIBUJOS.delete(c); else fn(); } }
let tReajuste;
addEventListener("resize", () => { clearTimeout(tReajuste); tReajuste = setTimeout(redibujarTodo, 150); });

function marcas(max, n = 4) {
  if (!(max > 0)) return [0, 1];
  const bruto = max / n, mag = 10 ** Math.floor(Math.log10(bruto));
  const paso = [1, 2, 2.5, 5, 10].map(m => m * mag).find(p => p >= bruto);
  const res = [];
  for (let v = 0; v <= Math.ceil(max / paso) * paso + paso / 1e6; v += paso) res.push(+v.toFixed(10));
  return res;
}
function caminoBarra(x, y, w, alto, r) {
  r = Math.min(r, w, alto / 2);
  return `M${x},${y}H${x + w - r}A${r},${r} 0 0 1 ${x + w},${y + r}V${y + alto - r}A${r},${r} 0 0 1 ${x + w - r},${y + alto}H${x}Z`;
}

/** Barras horizontales: items = [{etiqueta, valor, color?, tip?}] */
function barrasH(cont, items, { anchoEtiqueta = 150, fmtValor = v => fmt(v), alClic = null, maximo = null, nombre = "" } = {}) {
  const W = cont.clientWidth;
  if (!W) return;
  cont.replaceChildren();
  const fila = 30, grosor = 16, der = 96;
  const H = items.length * fila + 4;
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, role: "list", "aria-label": nombre }, cont);
  const max = maximo ?? (Math.max(0, ...items.map(i => i.valor)) || 1);
  const x0 = anchoEtiqueta, ancho = Math.max(10, W - x0 - der);
  items.forEach((it, i) => {
    const y = 2 + i * fila, w = Math.max(0, (it.valor / max) * ancho);
    const g = s("g", { class: "fila", tabindex: 0, role: "listitem", "aria-label": `${it.etiqueta}: ${fmtValor(it.valor)}` }, svg);
    s("text", { x: x0 - 10, y: y + fila / 2, class: "cat-texto", "text-anchor": "end", "dominant-baseline": "middle" }, g, it.etiqueta);
    if (w > 0) s("path", { d: caminoBarra(x0, y + (fila - grosor) / 2, w, grosor, 4), class: "marca-barra",
      style: `fill:${it.color || "var(--serie-1)"}` }, g);
    s("text", { x: x0 + w + 6, y: y + fila / 2, class: "valor-texto", "dominant-baseline": "middle" }, g, fmtValor(it.valor));
    s("rect", { x: 0, y, width: W, height: fila, class: "barra-hit" + (alClic ? " clic" : "") }, g);
    g.addEventListener("pointermove", ev => mostrarTip(ev.clientX, ev.clientY, fmtValor(it.valor), it.tip || it.etiqueta));
    g.addEventListener("pointerleave", ocultarTip);
    g.addEventListener("focus", () => { const r = g.getBoundingClientRect(); mostrarTip(r.left + x0 + w, r.top, fmtValor(it.valor), it.tip || it.etiqueta); });
    g.addEventListener("blur", ocultarTip);
    if (alClic) {
      g.addEventListener("click", () => alClic(it));
      g.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); alClic(it); } });
    }
  });
  s("line", { x1: x0, x2: x0, y1: 0, y2: H, class: "base" }, svg);
}

/** Serie semanal: línea de 2 px con lavado, cruz que sigue al puntero y máximo rotulado. */
function serieLinea(cont, puntos, nombre) {
  const W = cont.clientWidth;
  if (!W || !puntos.length) { if (W) cont.replaceChildren(h("p", { class: "tenue" }, "Sin datos para este filtro.")); return; }
  cont.replaceChildren();
  const H = 300, m = { l: 58, r: 24, t: 28, b: 30 };
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, height: H, tabindex: 0, role: "img",
    "aria-label": nombre + ". Usa las flechas para recorrer las semanas." }, cont);
  const xs = puntos.map(p => Date.parse(p.lunes));
  const t0 = xs[0], t1 = xs[xs.length - 1];
  const X = t => m.l + (t1 === t0 ? 0.5 : (t - t0) / (t1 - t0)) * (W - m.l - m.r);
  const mk = marcas(Math.max(...puntos.map(p => p.cantidad)));
  const ymax = mk[mk.length - 1];
  const Y = v => H - m.b - (v / ymax) * (H - m.t - m.b);
  for (const v of mk) {
    s("line", { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), class: v === 0 ? "base" : "grilla" }, svg);
    s("text", { x: m.l - 8, y: Y(v), class: "eje-texto", "text-anchor": "end", "dominant-baseline": "middle" }, svg, compacto(v));
  }
  const a0 = new Date(t0).getUTCFullYear(), a1 = new Date(t1).getUTCFullYear();
  if (a1 > a0) {
    for (let a = a0; a <= a1; a++) {
      const ini = Date.UTC(a, 0, 1);
      if (ini > t0) s("line", { x1: X(ini), x2: X(ini), y1: H - m.b, y2: H - m.b + 5, class: "base" }, svg);
      const medio = Math.min(Math.max(Date.UTC(a, 6, 1), t0), t1);
      s("text", { x: X(medio), y: H - 8, class: "eje-texto", "text-anchor": "middle" }, svg, a);
    }
  } else {
    const meses = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
    meses.forEach((nm, i) => {
      const t = Date.UTC(a0, i, 1);
      if (t >= t0 && t <= t1) s("text", { x: X(t), y: H - 8, class: "eje-texto", "text-anchor": "middle" }, svg, nm);
    });
  }
  const d = puntos.map((p, i) => `${i ? "L" : "M"}${X(xs[i]).toFixed(1)},${Y(p.cantidad).toFixed(1)}`).join("");
  s("path", { d: `${d}L${X(t1)},${Y(0)}L${X(t0)},${Y(0)}Z`, style: "fill:var(--lavado)" }, svg);
  s("path", { d, style: "fill:none;stroke:var(--serie-1);stroke-width:2;stroke-linejoin:round;stroke-linecap:round" }, svg);

  let ip = 0;
  puntos.forEach((p, i) => { if (p.cantidad > puntos[ip].cantidad) ip = i; });
  const px = X(xs[ip]), py = Y(puntos[ip].cantidad);
  s("circle", { cx: px, cy: py, r: 4, style: "fill:var(--serie-1);stroke:var(--superficie);stroke-width:2" }, svg);
  const ancla = px > W - 160 ? "end" : px < m.l + 120 ? "start" : "middle";
  s("text", { x: px, y: py - 10, class: "valor-texto", "text-anchor": ancla },
    svg, `Máximo: ${fmt(puntos[ip].cantidad)} (sem. ${puntos[ip].semana} de ${puntos[ip].anio})`);

  const cruz = s("line", { y1: m.t, y2: H - m.b, style: "stroke:var(--eje);stroke-width:1", visibility: "hidden" }, svg);
  const punto = s("circle", { r: 4, style: "fill:var(--serie-1);stroke:var(--superficie);stroke-width:2", visibility: "hidden" }, svg);
  const capa = s("rect", { x: m.l, y: 0, width: W - m.l - m.r, height: H - m.b, fill: "transparent" }, svg);
  let actual = -1;
  function marcar(i) {
    actual = i;
    const p = puntos[i], x = X(xs[i]), y = Y(p.cantidad);
    for (const [k, v] of [["x1", x], ["x2", x]]) cruz.setAttribute(k, v);
    cruz.setAttribute("visibility", "visible");
    punto.setAttribute("cx", x); punto.setAttribute("cy", y); punto.setAttribute("visibility", "visible");
    const r = svg.getBoundingClientRect(), k = r.width / W;
    mostrarTip(r.left + x * k, r.top + y * k, fmt(p.cantidad), `Semana epidemiológica ${p.semana} de ${p.anio}`);
  }
  function soltar() { cruz.setAttribute("visibility", "hidden"); punto.setAttribute("visibility", "hidden"); ocultarTip(); }
  capa.addEventListener("pointermove", ev => {
    const r = svg.getBoundingClientRect(), x = (ev.clientX - r.left) * W / r.width;
    let lo = 0, hi = xs.length - 1;
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (X(xs[mid]) < x) lo = mid; else hi = mid; }
    marcar(Math.abs(X(xs[lo]) - x) <= Math.abs(X(xs[hi]) - x) ? lo : hi);
  });
  capa.addEventListener("pointerleave", soltar);
  svg.addEventListener("blur", soltar);
  svg.addEventListener("keydown", e => {
    const mov = { ArrowLeft: -1, ArrowRight: 1, Home: -1e9, End: 1e9 }[e.key];
    if (mov == null) return;
    e.preventDefault();
    marcar(Math.min(puntos.length - 1, Math.max(0, (actual < 0 ? ip : actual) + mov)));
  });
}

function tiles(cont, lista) {
  cont.replaceChildren(...lista.map(t => h("div", { class: "tile" },
    h("div", { class: "tile-etiqueta" }, t.etiqueta),
    h("div", { class: "tile-valor" + (t.clase ? " " + t.clase : "") }, t.valor),
    t.nota ? h("div", { class: "tile-nota" }, t.nota) : null)));
}

/* ---------- pestañas ---------- */
function abrirPestana(nombre) {
  for (const b of $$(".nav-pasos [data-tab]")) {
    if (b.dataset.tab === nombre) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
  }
  for (const sec of $$(".tab")) sec.hidden = sec.id !== "tab-" + nombre;
  history.replaceState(null, "", "#" + nombre);
  scrollTo({ top: 0 });
  if (nombre === "datos" && !datosPedidos) cargarDatos();
  if (nombre === "comparacion" || nombre === "ia") cargarExperimentos();
  requestAnimationFrame(redibujarTodo);
}
for (const b of $$(".nav-pasos [data-tab]")) b.addEventListener("click", () => abrirPestana(b.dataset.tab));
for (const b of $$("[data-ir]")) b.addEventListener("click", () => abrirPestana(b.dataset.ir));
addEventListener("hashchange", () => { const n = location.hash.slice(1); if ($(`.nav-pasos [data-tab="${n}"]`)) abrirPestana(n); });

/* ---------- tema, modo presentación y avisos ---------- */
function aplicarAjustes() {
  const oscuro = localStorage.getItem("tema") === "oscuro", grande = localStorage.getItem("grande") === "1";
  document.documentElement.dataset.tema = oscuro ? "oscuro" : "claro";
  document.documentElement.toggleAttribute("data-grande", grande);
  $("#btn-tema").setAttribute("aria-pressed", oscuro);
  $("#btn-tema").textContent = oscuro ? "☀ Tema claro" : "☾ Tema oscuro";
  $("#btn-grande").setAttribute("aria-pressed", grande);
  $("#btn-grande").textContent = grande ? "A− Tamaño normal" : "A+ Modo presentación";
  requestAnimationFrame(redibujarTodo);
}
$("#btn-tema").addEventListener("click", () => { localStorage.setItem("tema", localStorage.getItem("tema") === "oscuro" ? "claro" : "oscuro"); aplicarAjustes(); });
$("#btn-grande").addEventListener("click", () => { localStorage.setItem("grande", localStorage.getItem("grande") === "1" ? "0" : "1"); aplicarAjustes(); });
aplicarAjustes();
function aviso(texto, tipo = "") {
  const a = h("div", { class: "aviso-flotante " + tipo, role: "status" }, texto);
  $("#avisos").append(a);
  setTimeout(() => a.remove(), 6000);
}

/* ---------- estado ---------- */
let ESTADO = null;
async function refrescarEstado() {
  try { ESTADO = await api("/api/estado"); } catch { ESTADO = null; }
  pintarEstado();
  pintarNodos();
  pintarDespliegue();
  if (ESTADO?.lago.cargado && !datosPedidos && !$("#tab-datos").hidden) cargarDatos();
  if (ESTADO?.tarea.activa && !sondeando) sondearTarea();
  if (ESTADO?.minio && !lagoListo && !lagoPidiendo) cargarLago();
}
function itemEstado(clase, titulo, detalle, alClic) {
  const icono = { bien: "✓", mal: "✕", espera: "…" }[clase];
  const li = h("li", { class: "item " + clase + (alClic ? " clic" : "") },
    h("span", { class: "ico", "aria-hidden": "true" }, icono), h("span", {}, titulo),
    detalle ? h("span", { class: "det" }, detalle) : null);
  if (alClic) li.addEventListener("click", alClic);
  return li;
}
function pintarEstado() {
  const c = $("#estado-lista");
  if (!ESTADO) { c.replaceChildren(itemEstado("mal", "Sin conexión con el panel", "¿Está corriendo python panel/servidor.py?")); return; }
  const e = ESTADO, vms = Object.values(e.vms).filter(Boolean).length;
  c.replaceChildren(
    e.minio ? itemEstado("bien", "Lago (MinIO) encendido")
      : itemEstado("mal", "Lago (MinIO) apagado", "En una terminal: docker compose up -d minio"),
    !e.ollama.activo ? itemEstado("mal", "IA apagada", "En una terminal: docker compose up -d ollama")
      : e.ollama.calentando ? itemEstado("espera", "IA preparándose", "Leyendo sus instrucciones (~2 min)")
      : e.ollama.en_memoria ? itemEstado("bien", "IA lista", e.ollama.modelo)
      : itemEstado("espera", "IA en reposo", "La primera pregunta tarda ~1 min"),
    vms === 3 ? itemEstado("bien", "Clúster encendido", "3 de 3 máquinas")
      : vms ? itemEstado("espera", `Clúster a medias (${vms}/3)`, "Usa «Preparar» en el paso 3")
      : itemEstado("mal", "Clúster apagado", "Usa «Preparar» en el paso 3", () => abrirPestana("cluster")),
    e.lago.cargado ? itemEstado("bien", "Datos cargados", `en ${fmt(e.lago.segundos_carga, 1)} s`)
      : e.lago.cargando ? itemEstado("espera", "Cargando datos…")
      : itemEstado("mal", "Datos sin cargar", "Clic para reintentar", () => api("/api/lago/cargar", { method: "POST" }).then(refrescarEstado)));
}
let NODO_CAIDO = null;
function pintarNodos() {
  const t = ESTADO?.tarea, trabajando = t?.activa && ["correr", "falla"].includes(t.accion);
  for (const n of $$("[data-nodo]")) {
    const id = n.dataset.nodo, on = ESTADO?.vms?.[id];
    let clase = on ? "encendida" : "apagada", texto = on ? "encendida" : "apagada";
    if (on && trabajando) { clase = "trabajando"; texto = id === "nodo0" ? "coordinando" : "trabajando"; }
    if (id === NODO_CAIDO) { clase = "caida"; texto = "worker detenido"; }
    n.className = "nodo " + clase;
    $(".nodo-estado", n).textContent = texto;
  }
}
function pintarDespliegue() {
  const p = $("#despliegue"), d = ESTADO?.despliegue;
  p.classList.remove("mal");
  if (!d) { p.textContent = "Todavía no hay datos repartidos: usa «Preparar»."; return; }
  const anios = d.anios.length > 1 ? `${d.anios[0]}-${d.anios.at(-1)}` : d.anios[0];
  if (d.horas_restantes != null && d.horas_restantes <= 0) {
    p.classList.add("mal");
    p.textContent = `✕ Las direcciones de descarga vencieron: usa «Preparar» para renovarlas (${anios}).`;
  } else {
    p.textContent = `Listo para consultar: año ${anios}, ${d.particiones} partes, ${fmt(d.filas)} filas. ` +
      `Las direcciones de descarga sirven por ${fmt(d.horas_restantes, 1)} h más.`;
  }
}

/* ---------- lago ---------- */
let lagoListo = false, lagoPidiendo = false;
async function cargarLago() {
  lagoPidiendo = true;
  try {
    const z = await api("/api/lago/zonas");
    $("#lago-filas").textContent = fmt(z.filas);
    tiles($("#lago-tiles"), [
      { etiqueta: "Años", valor: `${z.anios[0]}-${z.anios[1]}` },
      { etiqueta: "Regiones", valor: z.regiones },
      { etiqueta: "Particiones región-año", valor: z.particiones },
      { etiqueta: "Objetos en el bucket", valor: z.objetos },
    ]);
    const max = Math.max(...z.zonas.map(x => x.mb));
    $("#lago-zonas").replaceChildren(...z.zonas.map(x => h("div", { class: "zona" },
      h("div", {}, h("code", {}, x.zona), h("div", { class: "zona-barra" }, h("i", { style: `width:${(x.mb / max) * 100}%` }))),
      h("div", { class: "desc" }, x.descripcion),
      h("div", { class: "num" }, `${fmt(x.objetos)} obj.`),
      h("div", { class: "num" }, `${fmt(x.mb, 1)} MB`))));
    lagoListo = true;
  } catch (e) {
    $("#lago-zonas").replaceChildren(h("p", { class: "estado-mal" }, "✕ " + e.message));
  } finally {
    lagoPidiendo = false;
  }
}

/* ---------- datos ---------- */
let datosPedidos = false, ultimaSerie = null;
async function iniciarFiltros() {
  const o = await api("/api/opciones");
  $("#f-indicador").replaceChildren(...o.indicadores.map(i => h("option", { value: i.id }, i.descripcion)));
  $("#f-indicador").value = "atenciones_respiratorias";
  $("#f-region").append(...o.regiones.map(r => h("option", { value: r }, r)));
  for (const id of ["#f-desde", "#f-hasta"]) {
    for (let a = o.anios[0]; a <= o.anios[1]; a++) $(id).append(h("option", { value: a }, a));
  }
  $("#f-desde").value = o.anios[0];
  $("#f-hasta").value = o.anios[1];
  $("#btn-restablecer").addEventListener("click", () => {
    $("#f-indicador").value = "atenciones_respiratorias";
    $("#f-region").value = "";
    $("#f-desde").value = o.anios[0];
    $("#f-hasta").value = o.anios[1];
    cargarDatos();
  });
  $("#filtros").addEventListener("change", ev => {
    const d = $("#f-desde"), ha = $("#f-hasta");
    if (+d.value > +ha.value) (ev.target === d ? ha : d).value = ev.target.value;
    cargarDatos();
  });
}
async function cargarDatos() {
  if (!ESTADO?.lago.cargado) {
    $("#serie-sub").textContent = ESTADO?.lago.error ? "✕ " + ESTADO.lago.error : "Cargando el lago desde MinIO…";
    return;
  }
  datosPedidos = true;
  const q = new URLSearchParams(new FormData($("#filtros")));
  for (const g of $$("#tab-datos .grafico")) g.classList.add("cargando");
  try {
    const d = await api("/api/serie?" + q);
    ultimaSerie = d;
    pintarDatos(d);
  } catch (e) {
    $("#serie-sub").textContent = "✕ " + e.message;
  } finally {
    for (const g of $$("#tab-datos .grafico")) g.classList.remove("cargando");
  }
}
function pintarDatos(d) {
  const per = d.desde === d.hasta ? `${d.desde}` : `${d.desde}-${d.hasta}`;
  $("#datos-ms").textContent = `DuckDB sobre el Parquet de MinIO · ${fmt(d.ms, 0)} ms`;
  const p = d.kpi.pico;
  tiles($("#datos-tiles"), [
    { etiqueta: `Total ${per}`, valor: fmt(d.kpi.total), nota: d.region },
    { etiqueta: "Semana más alta", valor: p ? fmt(p.cantidad) : "—", nota: p ? `Semana epidemiológica ${p.semana} de ${p.anio}` : "" },
    { etiqueta: "Promedio semanal", valor: fmt(d.kpi.promedio_semanal) },
    { etiqueta: "Semanas en la serie", valor: fmt(d.kpi.semanas) },
  ]);
  const titulo = d.descripcion.charAt(0).toUpperCase() + d.descripcion.slice(1);
  $("#serie-titulo").textContent = `${titulo} por semana`;
  $("#serie-sub").textContent = `${d.region}, ${per}. Semanas epidemiológicas DEIS (domingo a sábado). Pasa el puntero sobre la línea para ver cada una.`;
  registrar($("#serie-grafico"), () => serieLinea($("#serie-grafico"), d.semanas, `${titulo}, ${d.region}, ${per}`));
  const sel = $("#f-region").value;
  registrar($("#ranking-grafico"), () => barrasH($("#ranking-grafico"), d.ranking.map(r => ({
    etiqueta: r.region, valor: r.cantidad, tip: `${r.region}, ${per}`,
    color: !sel || sel === r.region ? "var(--serie-1)" : "var(--gris-ref)",
  })), { anchoEtiqueta: 140, nombre: "Total por región", alClic: it => {
    $("#f-region").value = $("#f-region").value === it.etiqueta ? "" : it.etiqueta;
    cargarDatos();
  } }));
  $("#anio-sub").textContent = d.region;
  const filas = d.por_anio.map((x, i) => {
    const prev = d.por_anio[i - 1];
    const varr = prev ? ((x.cantidad - prev.cantidad) / prev.cantidad) * 100 : null;
    return h("tr", {}, h("td", {}, x.anio), h("td", { class: "num" }, fmt(x.cantidad)),
      h("td", { class: "num" }, varr == null ? "—" : (varr > 0 ? "+" : "") + fmt(varr, 1) + " %"));
  });
  $("#anio-tabla").replaceChildren(
    h("thead", {}, h("tr", {}, h("th", {}, "Año"), h("th", { class: "num" }, "Total"), h("th", { class: "num" }, "vs. año anterior"))),
    h("tbody", {}, filas));
}

/* ---------- tareas (clúster, verificación, DuckDB) ---------- */
const CONSOLA = { preparar: "cluster", correr: "cluster", falla: "cluster", detener: "cluster", verificar: "verificar", duckdb: "duckdb" };
let tareaId = null, vistas = 0, sondeando = false, terminada = null, resultadoCluster = {};

async function lanzarTarea(accion) {
  try {
    await api("/api/tarea/" + accion, { method: "POST" });
  } catch (e) {
    aviso("✕ " + e.message, "mal");
    return;
  }
  if (!sondeando) sondearTarea();
}
for (const b of $$("[data-tarea]")) b.addEventListener("click", () => lanzarTarea(b.dataset.tarea));
$("#ver-ssh").addEventListener("change", ev => $('[data-consola="cluster"]').classList.toggle("con-ssh", ev.target.checked));

function claseLinea(l) {
  if (l.startsWith("▶")) return "l-cmd";
  if (l.startsWith("$ ")) return "l-ssh";
  if (/worker_caido|detenido con|FALLA|\[terminó con código|\[error|DISTINT|Traceback/.test(l)) return "l-mal";
  if (/IDÉNTICO|COMPLETO|\d+\/\d+ OK|workers reiniciados|DuckDB desde MinIO/.test(l)) return "l-bien";
  return "";
}
async function sondearTarea() {
  sondeando = true;
  try {
    const t = await api("/api/tarea?desde=" + vistas);
    if (t.id !== tareaId) {                       // tarea nueva: limpiar su consola y pedir desde el inicio
      tareaId = t.id;
      vistas = 0;
      if (t.accion) {
        const c = $(`[data-consola="${CONSOLA[t.accion]}"]`);
        const det = c.closest("details");
        if (det) det.hidden = false;
        c.replaceChildren();
        empezarTarea(t.accion);
      }
      sondeando = false;
      if (t.accion) return sondearTarea();
      return;
    }
    if (t.accion) {
      const c = $(`[data-consola="${CONSOLA[t.accion]}"]`);
      const abajo = c.scrollHeight - c.scrollTop - c.clientHeight < 30;
      for (const l of t.lineas) {
        c.append(h("span", { class: claseLinea(l) }, l + "\n"));
        leerLinea(t.accion, l);
      }
      if (abajo) c.scrollTop = c.scrollHeight;
      vistas = t.total;
    }
    for (const b of $$("[data-tarea]")) {
      b.disabled = t.activa;
      b.classList.toggle("corriendo", t.activa && b.dataset.tarea === t.accion);
    }
    if (ESTADO) ESTADO.tarea = { accion: t.accion, activa: t.activa };
    pintarNodos();
    pintarProgreso(t);
    if (t.activa) { setTimeout(sondearTarea, 400); return; }
    if (t.accion && t.codigo != null && terminada !== t.id) { terminada = t.id; terminarTarea(t); }
  } catch { /* el servidor se reinició: se reintenta con el estado */ }
  sondeando = false;
}
const NOMBRE_TAREA = { preparar: "Preparando el clúster", correr: "Corriendo la consulta en el clúster",
  falla: "Consulta con falla en vivo", detener: "Apagando el clúster", verificar: "Verificando el lago", duckdb: "Corriendo DuckDB" };
const DURACION = { preparar: 45, correr: 30, falla: 40, detener: 10, verificar: 3, duckdb: 4 };
function pintarProgreso(t) {
  const caja = $("#progreso");
  if (!t.activa || CONSOLA[t.accion] !== "cluster") { caja.hidden = true; return; }
  caja.hidden = false;
  $("#progreso-titulo").textContent = NOMBRE_TAREA[t.accion] + "…";
  $("#progreso-tiempo").textContent = `${fmt(t.segundos || 0, 0)} s de ≈${DURACION[t.accion]} s`;
  $("#progreso-relleno").style.width = Math.min(95, ((t.segundos || 0) / DURACION[t.accion]) * 100) + "%";
}
function banner(el, clase, titulo, detalle) {
  el.hidden = false;
  el.className = "banner " + clase;
  el.replaceChildren(h("div", {}, titulo, detalle ? h("small", {}, detalle) : null));
}
function empezarTarea(accion) {
  if (["correr", "falla"].includes(accion)) { resultadoCluster = { accion }; NODO_CAIDO = null; pintarCluster(); $("#cluster-banner").hidden = true; }
  if (accion === "verificar") $("#lago-verif").hidden = true;
  if (accion === "duckdb") $("#duckdb-res").replaceChildren();
}
const num = t => +t.replace(/[.,](?=\d{3}\b)/g, "").replace(",", ".");
function leerLinea(accion, l) {
  let m;
  if ((m = l.match(/worker de (nodo\d) detenido/))) { NODO_CAIDO = m[1]; resultadoCluster.caido = m[1]; }
  if (/workers reiniciados/.test(l)) NODO_CAIDO = null;
  if ((m = l.match(/(t-\d+) (\S+) en (nodo\d) \(intento \d+\): worker_caido/))) resultadoCluster.reasignada = `${m[2]} (${m[1]})`;
  if ((m = l.match(/COMPLETO: (\d+) filas de resultado, suma ([\d,]+) \| reintentos (\d+) \| t_total ([\d.]+) s/))) {
    Object.assign(resultadoCluster, { filas: +m[1], suma: num(m[2]), reintentos: +m[3], t: +m[4] });
    pintarCluster();
  }
  if ((m = l.match(/comparación con DuckDB sobre Parquet: (\S+) \((\d+) filas\)/))) {
    resultadoCluster.identico = m[1] === "IDÉNTICO";
    pintarCluster();
  }
  if ((m = l.match(/(\d+)\/(\d+) OK \| ([\d.]+) s/))) {
    const ok = m[1] === m[2];
    banner($("#lago-verif"), ok ? "" : "mal", `${ok ? "✓ Todo intacto:" : "✕ Hay diferencias:"} ${m[1]} de ${m[2]} archivos coinciden con su huella SHA-256`,
      `Revisado en ${fmt(+m[3], 1)} s`);
  }
  if ((m = l.match(/DuckDB desde MinIO \(([^)]+)\): ([\d.]+) filas leídas -> ([\d.]+) filas de resultado.*\| ([\d.]+) s/))) {
    $("#duckdb-res").append(h("div", { class: "tile" },
      h("div", { class: "tile-etiqueta" }, `DuckDB desde MinIO, ${m[1]}`),
      h("div", { class: "tile-valor" }, segundos(+m[4])),
      h("div", { class: "tile-nota" }, `${m[2]} filas leídas → ${m[3]} filas de resultado`)));
  }
}
function pintarCluster() {
  const r = resultadoCluster, lista = [];
  if (r.t != null) {
    lista.push({ etiqueta: "Tiempo del clúster", valor: segundos(r.t), nota: r.accion === "falla" ? "con un worker detenido a los 8 s" : "2 workers, año 2025" });
    lista.push({ etiqueta: "Filas de resultado", valor: fmt(r.filas), nota: `suma ${fmt(r.suma)} atenciones` });
    lista.push({ etiqueta: "Reintentos", valor: fmt(r.reintentos), nota: r.reasignada ? `reasignada: ${r.reasignada}` : r.caido ? `${r.caido} detenido` : "sin fallas" });
  }
  if (r.identico != null) lista.push({ etiqueta: "Comparación con DuckDB", valor: r.identico ? "✓ Idéntico" : "✕ Distinto",
    clase: r.identico ? "estado-bien" : "estado-mal", nota: "referencia independiente sobre Parquet" });
  tiles($("#cluster-tiles"), lista);
}
function terminarTarea(t) {
  NODO_CAIDO = null;
  const r = resultadoCluster;
  if (["correr", "falla"].includes(t.accion) && r.accion === t.accion) {
    if (r.identico) {
      banner($("#cluster-banner"), "", t.accion === "falla"
        ? `✓ Se cayó ${r.caido || "un worker"} y aun así el resultado es idéntico al de DuckDB`
        : "✓ El clúster dio exactamente el mismo resultado que DuckDB",
        `${fmt(r.filas)} filas en ${segundos(r.t)}` + (r.reintentos ? ` · ${r.reintentos} tarea reasignada a otro worker` : ""));
    } else if (t.codigo) {
      banner($("#cluster-banner"), "mal", "✕ La consulta no terminó", "Mira el detalle técnico abajo; si una máquina no responde, usa «Preparar».");
    }
  }
  if (t.accion === "preparar") aviso(t.codigo ? "✕ No se pudo preparar el clúster" : "✓ Clúster listo para consultar", t.codigo ? "mal" : "bien");
  if (t.accion === "detener") aviso("Clúster apagado");
  if (t.accion === "detener" || t.accion === "preparar") setTimeout(refrescarEstado, 1500);
  refrescarEstado();
}

/* ---------- comparación (E3) y evaluación de la IA (E5) ---------- */
let experimentos = null;
async function cargarExperimentos() {
  if (experimentos) return;
  try { experimentos = await api("/api/experimentos"); } catch { return; }
  const e3 = experimentos.e3;
  const corto = m => m.replace(/Clúster propio, (\d) worker\(s\).*/, (_, n) => `Clúster propio, ${n} worker${n > 1 ? "s" : ""}`);
  const uno = e3.find(x => /1 worker/.test(x.motor)), dos = e3.find(x => /2 worker/.test(x.motor));
  const dmin = e3.find(x => /DuckDB, Parquet desde MinIO/.test(x.motor));
  const lista = [];
  if (dos) lista.push({ etiqueta: "Clúster propio, 2 workers", valor: segundos(dos.mediana), nota: "52,1 M filas, csv.gz desde MinIO" });
  if (dmin) lista.push({ etiqueta: "DuckDB desde MinIO", valor: segundos(dmin.mediana), nota: `≈${fmt(dos.mediana / dmin.mediana, 0)} veces más rápido` });
  if (uno && dos) lista.push({ etiqueta: "Speedup con 2 workers", valor: fmt(uno.mediana / dos.mediana, 2) + "×", nota: uno.mediana / dos.mediana >= 1.5 ? `sobre la meta de 1,5× (mediana de ${dos.n} corridas)` : "⚠ bajo la meta de 1,5× (las VM comparten núcleos)" });
  lista.push({ etiqueta: "Resultados iguales a la referencia", valor: `✓ ${e3.filter(x => x.identico).length}/${e3.length}`, clase: "estado-bien", nota: "6.704 filas de resultado" });
  tiles($("#comp-tiles"), lista);
  registrar($("#e3-grafico"), () => barrasH($("#e3-grafico"), e3.map(x => ({
    etiqueta: corto(x.motor), valor: x.mediana, tip: `${x.motor} · mediana de ${x.n} corrida(s)`,
    color: x.motor.startsWith("Clúster") ? "var(--serie-1)" : "var(--gris-ref)",
  })), { anchoEtiqueta: 230, fmtValor: segundos, nombre: "Mediana del tiempo por motor" }));
  $("#e5-tabla").replaceChildren(h("tbody", {}, experimentos.e5.map(x =>
    h("tr", {}, h("td", {}, x.metrica), h("td", { class: "num" }, x.valor.replace(/(\d)\.(\d)/g, "$1,$2"))))));
}

/* ---------- asistente ---------- */
const EJEMPLOS = [
  ["Sobre el proyecto", "¿De qué se trata esto?"],
  ["Para qué sirve", "¿Qué podría prevenir con esta información?"],
  ["Próximo invierno", "¿Qué podríamos hacer para el próximo invierno?"],
  ["Desfase", "¿Con cuántas semanas de anticipación las consultas respiratorias anuncian las hospitalizaciones en Ñuble?"],
  ["Comparar años", "¿Cómo cambiaron las consultas por influenza entre 2019 y 2024?"],
  ["Comparar regiones", "¿Hubo más atenciones respiratorias en Valparaíso o en Biobío en 2025?"],
  ["Por mes", "¿En qué mes hay más consultas por influenza?"],
  ["Por edad", "¿Qué grupos de edad consultan más por neumonía en 2023?"],
  ["Establecimiento", "¿En qué tipo de establecimiento se atienden más urgencias en la Metropolitana en 2024?"],
  ["Porcentaje", "¿Qué porcentaje de las urgencias son respiratorias entre 2023 y 2025?"],
  ["Ranking", "¿Qué 5 regiones tuvieron más accidentes de tránsito en 2024?"],
  ["Semana más alta", "¿En qué semana de 2025 hubo más atenciones respiratorias en la Metropolitana?"],
  ["Hospitalización", "¿Cuántas hospitalizaciones respiratorias hubo por cada 100 atenciones respiratorias en Biobío entre 2022 y 2025?"],
];
$("#ejemplos").replaceChildren(...EJEMPLOS.map(([tipo, q]) => {
  const b = h("button", { class: "ejemplo", type: "button" }, h("small", {}, tipo), q);
  b.addEventListener("click", () => preguntar(q));
  return b;
}));
$("#btn-limpiar").addEventListener("click", () => {
  for (const b of $$("#hilo .burbuja")) b.remove();
  $("#hilo-vacio").hidden = false;
  $("#btn-limpiar").hidden = true;
});
$("#form-ia").addEventListener("submit", ev => {
  ev.preventDefault();
  const q = $("#ia-texto").value.trim();
  if (q.length >= 3) preguntar(q);
});

let preguntando = false;
async function preguntar(q) {
  if (preguntando) return;
  preguntando = true;
  $("#ia-texto").value = "";
  for (const b of [$("#ia-enviar"), ...$$(".ejemplo")]) b.disabled = true;
  const hilo = $("#hilo");
  $("#hilo-vacio").hidden = true;
  $("#btn-limpiar").hidden = false;
  hilo.append(h("div", { class: "burbuja usuario" }, q));
  const reloj = h("span", {}, "0 s");
  const burbuja = h("div", { class: "burbuja ia pensando" },
    h("div", { class: "texto" }, "Pensando: la IA decide qué consultar, DuckDB calcula y la IA escribe la respuesta"),
    h("div", { class: "meta" }, reloj));
  hilo.append(burbuja);
  hilo.scrollTop = hilo.scrollHeight;
  const t0 = performance.now();
  const intervalo = setInterval(() => { reloj.textContent = fmt((performance.now() - t0) / 1000, 0) + " s"; }, 500);
  try {
    const r = await api("/api/ia", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ pregunta: q }) });
    pintarRespuesta(burbuja, r);
  } catch (e) {
    burbuja.className = "burbuja ia";
    burbuja.replaceChildren(h("div", { class: "texto estado-mal" }, "✕ " + e.message));
  } finally {
    clearInterval(intervalo);
    preguntando = false;
    for (const b of [$("#ia-enviar"), ...$$(".ejemplo")]) b.disabled = false;
    hilo.scrollTop = hilo.scrollHeight;
    refrescarEstado();
  }
}
function pintarRespuesta(burbuja, r) {
  burbuja.className = "burbuja ia";
  const sello = { ok: "✓ Cifras verificadas", reemplazada: "Cifra dudosa: se muestran las cifras del lago", error: "✕ No se pudo armar la consulta", fuera_de_tema: "Fuera del tema", sobre_el_proyecto: "Respondió sin consultar datos" }[r.verificacion];
  const fuera = r.verificacion === "fuera_de_tema" || r.verificacion === "sobre_el_proyecto";
  const i = fuera ? {} : (r.interpretacion || {});
  const anios = i.anio_desde ? (i.anio_hasta && i.anio_hasta !== i.anio_desde ? `${i.anio_desde}-${i.anio_hasta}` : `${i.anio_desde}`) : null;
  const meta = h("div", { class: "meta" },
    h("span", { class: "sello " + r.verificacion }, sello),
    i.consulta && i.consulta !== "fuera_de_alcance" ? h("span", { class: "etiqueta" }, "consulta: ", h("code", {}, i.consulta)) : null,
    i.indicador && i.consulta !== "fuera_de_alcance" ? h("span", { class: "etiqueta" }, h("code", {}, i.indicador)) : null,
    i.region ? h("span", { class: "etiqueta" }, i.region) : null,
    anios && i.consulta !== "fuera_de_alcance" ? h("span", { class: "etiqueta" }, anios) : null,
    r.reintento ? h("span", { class: "etiqueta" }, "1 reintento") : null,
    (r.llamadas || []).length > 1 ? h("span", { class: "etiqueta", title: r.llamadas.map(x => x.consulta).join(", ") },
      `${r.llamadas.length} consultas`) : null,
    r.corregida ? h("span", { class: "etiqueta" }, "corrigió una cifra") : null,
    h("span", {}, `${fmt(r.tiempos_s?.total ?? 0, 1)} s · ${r.modelo}`));
  burbuja.replaceChildren(h("div", { class: "texto" }, r.respuesta), meta);
  const g = h("div", { class: "grafico" });
  burbuja.append(g);
  graficoResultado(g, r.resultado);
  if (r.verificacion === "reemplazada" && r.texto_modelo) {
    burbuja.append(h("details", {}, h("summary", {}, "Ver el texto descartado"),
      h("p", {}, r.texto_modelo), h("p", { class: "tenue" }, "Números que no estaban en el resultado: " + (r.numeros_no_encontrados || []).join(", "))));
  }
  if (r.resultado && !fuera) {
    burbuja.append(h("details", {}, h("summary", {}, "Ver el resultado de DuckDB (JSON)"), h("pre", {}, JSON.stringify(r.resultado, null, 2))));
  }
}
function graficoResultado(g, res) {
  if (!res) return;
  const op = { anchoEtiqueta: 150 };
  let items = null;
  if (res.consulta === "total" && Object.keys(res.por_anio).length > 1) {
    items = Object.entries(res.por_anio).map(([a, v]) => ({ etiqueta: a, valor: v, tip: `${res.region}, ${a}` }));
  } else if (res.consulta === "ranking_regiones") {
    items = res.ranking.map(x => ({ etiqueta: `${x.puesto}. ${x.region}`, valor: x.total }));
  } else if (res.consulta === "razon_hospitalizacion" && Object.keys(res.por_anio).length > 1) {
    items = Object.entries(res.por_anio).map(([a, v]) => ({ etiqueta: a, valor: v.por_cada_100, tip: `por cada 100 atenciones, ${a}` }));
    op.fmtValor = v => fmt(v, 2);
  } else if (res.consulta === "desfase") {
    items = Object.entries(res.correlacion_por_desfase).map(([k, v]) => ({
      etiqueta: `${k} semana${k === "1" ? "" : "s"} después`, valor: Math.max(0, v), tip: "correlación de Pearson",
      color: +k === res.desfase_mas_alto ? "var(--serie-1)" : "var(--gris-ref)" }));
    op.fmtValor = v => fmt(v, 3);
    op.maximo = 1;
  } else if (res.consulta === "comparar_anios") {
    items = [[res.anio_a, res.valor_a], [res.anio_b, res.valor_b]].map(([a, v]) => ({ etiqueta: String(a), valor: v, tip: `${res.region}, ${a}` }));
  } else if (res.consulta === "comparar_regiones") {
    items = [[res.region, res.valor_region], [res.region_2, res.valor_region_2]].map(([r, v]) => ({ etiqueta: r, valor: v }));
  } else if (res.consulta === "por_edad" || res.consulta === "por_establecimiento") {
    const lista = res.por_grupo_de_edad || res.por_tipo_de_establecimiento;
    items = lista.map(x => ({ etiqueta: x.grupo, valor: x.porcentaje, tip: `${fmt(x.total)} atenciones` }));
    op.fmtValor = v => fmt(v, 1) + " %";
  } else if (res.consulta === "por_mes") {
    items = res.promedio_por_mes.map(x => ({ etiqueta: x.mes, valor: x.promedio, tip: "promedio mensual",
      color: x.mes === res.mes_con_mas ? "var(--serie-1)" : "var(--gris-ref)" }));
    op.anchoEtiqueta = 100;
  } else if (res.consulta === "proporcion" && Object.keys(res.por_anio).length > 1) {
    items = Object.entries(res.por_anio).map(([a, v]) => ({ etiqueta: a, valor: v, tip: "del total de atenciones" }));
    op.fmtValor = v => fmt(v, 1) + " %";
  } else if (res.consulta === "plan_invierno") {
    const region = /todo el pa/i.test(res.region) ? "" : res.region;
    const q = new URLSearchParams({ indicador: "atenciones_respiratorias", region, desde: res.anio_desde, hasta: res.anio_hasta });
    api("/api/serie?" + q).then(d => registrar(g, () => serieLinea(g, d.semanas,
      `Consultas respiratorias por semana, ${d.region}, ${res.anio_desde}-${res.anio_hasta}`))).catch(() => {});
    return;
  } else if (res.consulta === "peak_semanal") {
    const region = /todo el pa/i.test(res.region) ? "" : res.region;
    const q = new URLSearchParams({ indicador: res.indicador, region, desde: res.anio, hasta: res.anio });
    api("/api/serie?" + q).then(d => registrar(g, () => serieLinea(g, d.semanas, `${d.descripcion}, ${d.region}, ${res.anio}`))).catch(() => {});
    return;
  }
  if (items) registrar(g, () => barrasH(g, items, op));
}

/* ---------- inicio ---------- */
(async function iniciar() {
  await refrescarEstado();
  setInterval(refrescarEstado, 4000);
  setInterval(() => { if (!sondeando) sondearTarea(); }, 3000);
  await iniciarFiltros().catch(() => {});
  sondearTarea();
  const inicial = location.hash.slice(1);
  abrirPestana($(`.nav-pasos [data-tab="${inicial}"]`) ? inicial : "lago");
})();
