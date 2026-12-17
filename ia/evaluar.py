"""E5: evalúa el asistente de IA local con preguntas de respuesta conocida (ia/preguntas.jsonl).

    python ia/evaluar.py                      # modelo por defecto (qwen3:4b), modo agente
    python ia/evaluar.py --modo menu          # modo anterior: una consulta del menú y textos fijos
    python ia/evaluar.py --modelo qwen3:1.7b
    python ia/evaluar.py --solo 1,9,28        # algunas preguntas
    python ia/evaluar.py --preguntas ia/preguntas_nuevas.jsonl   # preguntas que no se usaron para ajustar el prompt
    python ia/evaluar.py --etiqueta corto     # guarda en E5_<modelo>_<modo>_corto.* (no pisa la anterior)

Por pregunta se mide:
  - consulta correcta y parámetros correctos (solo los que importan para esa consulta);
  - resultado correcto: el resultado que obtuvo el asistente es idéntico al de la consulta esperada;
  - verificación de cifras: ok (texto del modelo aceptado), reemplazada (se usó la plantilla) o error;
  - tiempos (interpretar, consultar, redactar, total) y tokens/s que informa Ollama.
Además, una referencia independiente: los totales y razones esperados se recalculan con DuckDB directo sobre las
particiones .csv.gz (sin pasar por el Parquet ni por consultas_lago), para comprobar el menú de consultas.

Salida: resultados/ia/E5_<modelo>_<modo>.jsonl (una línea por pregunta) y E5_<modelo>_<modo>_resumen.md.
En modo agente la IA puede hacer varias consultas: cuenta como correcta si alguna coincide con la esperada.
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asistente as A  # noqa: E402
import consultas_lago as CL  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "resultados" / "ia"
CAMPOS = {  # parámetros que cuentan en cada consulta
    "total": ("indicador", "region", "anio_desde", "anio_hasta"),
    "peak_semanal": ("indicador", "region", "anio_desde"),
    "ranking_regiones": ("indicador", "anio_desde", "anio_hasta", "n", "orden"),
    "razon_hospitalizacion": ("region", "anio_desde", "anio_hasta"),
    "desfase": ("region", "anio_desde", "anio_hasta"),
    "comparar_anios": ("indicador", "region", "anio_desde", "anio_hasta"),
    "comparar_regiones": ("indicador", "region", "region_2", "anio_desde", "anio_hasta"),
    "por_edad": ("indicador", "region", "anio_desde", "anio_hasta"),
    "por_establecimiento": ("indicador", "region", "anio_desde", "anio_hasta"),
    "por_mes": ("indicador", "region", "anio_desde", "anio_hasta"),
    "proporcion": ("indicador", "region", "anio_desde", "anio_hasta"),
    "plan_invierno": ("region",),
    "sobre_el_proyecto": (),  # en modo agente la IA responde sola, sin elegir un tema
    "fuera_de_alcance": (),
}


def normal(campo: str, v):
    if campo in ("region", "region_2"):
        try:
            return CL.codigo_region(v)
        except CL.ErrorConsulta:
            return ("desconocida", v)
    if campo == "anio_hasta" and v is None:
        return None
    return v


def parametros_ok(esperado: dict, obtenido: dict | None) -> tuple[bool, list[str]]:
    if not obtenido or obtenido.get("consulta") != esperado["consulta"]:
        return False, ["consulta"]
    malos = [c for c in CAMPOS[esperado["consulta"]] if normal(c, esperado.get(c)) != normal(c, obtenido.get(c))]
    return not malos, malos


def referencia_csv() -> duckdb.DuckDBPyConnection:
    """Sumas por región, año y causa leídas directo de los .csv.gz (camino independiente del Parquet)."""
    ruta = str(RAIZ / "datos" / "particiones" / "urgencias-region-anio" / "*.csv.gz").replace("\\", "/")
    db = duckdb.connect()
    db.execute(f"""CREATE TABLE ref AS SELECT codigo_region, anio, id_causa, sum(cantidad)::BIGINT AS v
        FROM read_csv('{ruta}', header = true, auto_detect = true) GROUP BY ALL""")
    return db


def comprobar_referencia(db, esp: dict, res: dict) -> bool | None:
    c = esp["consulta"]
    if c not in ("total", "razon_hospitalizacion"):
        return None
    cod = CL.codigo_region(esp.get("region"))
    d, h = esp["anio_desde"], esp.get("anio_hasta") or esp["anio_desde"]
    filtro = f"anio BETWEEN {d} AND {h}" + ("" if cod is None else f" AND codigo_region = {cod}")
    suma = lambda causa: db.execute(f"SELECT coalesce(sum(v), 0) FROM ref WHERE {filtro} AND id_causa = {causa}").fetchone()[0]
    if c == "total":
        return suma(CL.INDICADORES[esp["indicador"]][0]) == res["total"]
    return round(100 * suma(7) / suma(2), 2) == res["por_cada_100"]


def memoria_ollama() -> str:
    r = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.Name}} {{.MemUsage}}"],
                       capture_output=True, text=True, encoding="utf-8")
    return next((l for l in r.stdout.splitlines() if "ollama" in l), "?")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--modelo", default=A.MODELO)
    ap.add_argument("--solo", help="ids separados por coma")
    ap.add_argument("--modo", choices=["agente", "menu"], default="agente")
    ap.add_argument("--preguntas", default="ia/preguntas.jsonl",
                    help="archivo de preguntas (ia/preguntas_nuevas.jsonl: no se usaron para ajustar las instrucciones)")
    ap.add_argument("--etiqueta", help="sufijo del archivo de salida, para no pisar una evaluación anterior")
    a = ap.parse_args()
    preguntas = [json.loads(l) for l in (RAIZ / a.preguntas).read_text(encoding="utf-8").splitlines() if l]
    if a.solo:
        ids = {int(x) for x in a.solo.split(",")}
        preguntas = [p for p in preguntas if p["id"] in ids]

    t0 = time.perf_counter()
    lago = CL.Lago()
    ref = referencia_csv()
    print(f"Lago {lago.segundos_carga:.1f} s; referencia csv.gz lista en {time.perf_counter() - t0:.1f} s")
    asis = A.Asistente(a.modelo, lago)
    responder = asis.responder if a.modo == "agente" else asis.responder_menu
    responder("¿Cuántas atenciones de urgencia hubo en Chile en 2025?")   # calentamiento: carga el modelo (no cuenta)

    nombre = a.modelo.replace(":", "_").replace("/", "_") + "_" + a.modo
    if Path(a.preguntas).stem != "preguntas":
        nombre += "_" + Path(a.preguntas).stem.replace("preguntas_", "")
    if a.etiqueta:
        nombre += "_" + a.etiqueta
    SALIDA.mkdir(parents=True, exist_ok=True)
    filas = []
    with open(SALIDA / f"E5_{nombre}.jsonl", "w", encoding="utf-8") as f:
        for p in preguntas:
            esp = p["esperado"]
            reg = responder(p["pregunta"])
            final = reg.get("interpretacion_corregida") or reg["interpretacion"]
            if reg.get("llamadas"):   # agente: se evalúa la consulta que corresponde a la esperada, si la hizo
                final = next((x for x in reg["llamadas"] if x.get("consulta") == esp["consulta"]), reg["llamadas"][0])
            ok, malos = parametros_ok(esp, final)
            if esp["consulta"] == "fuera_de_alcance" and reg["resultado"] is None:
                ok, malos = True, []                    # rechazada por validación: tampoco inventa una respuesta
            if esp["consulta"] in ("fuera_de_alcance", "sobre_el_proyecto"):
                res_ok = ok
            else:
                res_esp = lago.ejecutar(esp["consulta"], esp)
                res_ok = res_esp in (reg.get("resultados") or [reg["resultado"]])
            fila = {"id": p["id"], "pregunta": p["pregunta"], "esperado": esp, "obtenido": final,
                    "consulta_ok": bool(final) and final.get("consulta") == esp["consulta"], "parametros_ok": ok,
                    "campos_mal": malos, "resultado_ok": res_ok,
                    "referencia_csv_ok": comprobar_referencia(ref, esp, lago.ejecutar(esp["consulta"], esp))
                    if esp["consulta"] in ("total", "razon_hospitalizacion") else None,
                    "verificacion": reg["verificacion"],
                    "reintento": "interpretacion_corregida" in reg or bool(reg.get("corregida")),
                    "consultas_hechas": len(reg.get("llamadas") or []),
                    "respuesta": reg["respuesta"], "texto_modelo_descartado": reg.get("texto_modelo"),
                    "tiempos_s": reg["tiempos_s"], "ollama": reg["ollama"]}
            f.write(json.dumps(fila, ensure_ascii=False, default=str) + "\n")
            f.flush()
            filas.append(fila)
            print(f"{p['id']:>2} {'OK ' if res_ok else 'MAL'} {reg['verificacion']:<11} {reg['tiempos_s']['total']:>6.1f} s"
                  f"  {p['pregunta'][:60]}" + (f"  (mal: {','.join(malos)})" if malos else ""))
    resumir(filas, f"{a.modelo}, modo {a.modo}", memoria_ollama(), time.perf_counter() - t0, nombre, a.preguntas)
    return 0


def resumir(filas: list[dict], modelo: str, memoria: str, dur: float, nombre: str, archivo: str = "ia/preguntas.jsonl") -> None:
    n = len(filas)
    pct = lambda k: f"{sum(1 for x in filas if x[k])}/{n} ({100 * sum(1 for x in filas if x[k]) / n:.0f} %)"
    ver = {v: sum(1 for x in filas if x["verificacion"] == v) for v in ("ok", "reemplazada", "error", "fuera_de_tema", "sobre_el_proyecto")}
    refs = [x["referencia_csv_ok"] for x in filas if x["referencia_csv_ok"] is not None]
    tot = [x["tiempos_s"]["total"] for x in filas]
    tps = [m["tokens_por_s"] for x in filas for m in x["ollama"] if m.get("tokens_por_s")]
    porc = {}
    for x in filas:
        c = x["esperado"]["consulta"]
        a, b = porc.get(c, (0, 0))
        porc[c] = (a + x["resultado_ok"], b + 1)
    lineas = [
        f"# E5 — Asistente con IA local ({modelo})", "",
        f"Fecha: {datetime.now():%d-%m-%Y %H:%M}. {n} preguntas de `{archivo}`, una corrida, temperatura 0.",
        f"Duración total {dur / 60:.1f} min. Memoria del contenedor de Ollama al final: {memoria}.", "",
        "| Métrica | Valor |", "|---|---|",
        f"| Consulta correcta | {pct('consulta_ok')} |",
        f"| Consulta y parámetros correctos | {pct('parametros_ok')} |",
        f"| Resultado correcto (igual al de la consulta esperada) | {pct('resultado_ok')} |",
        f"| Texto del modelo aceptado por la verificación de cifras | {ver['ok']}/{n} |",
        f"| Texto reemplazado por plantilla / sin consulta válida | {ver['reemplazada']}/{n} / {ver['error']}/{n} |",
        f"| Fuera del tema (texto fijo) | {ver['fuera_de_tema']}/{n} |",
        f"| Sin consultar datos (sobre el proyecto, saludos) | {ver['sobre_el_proyecto']}/{n} |",
        f"| Reintento de consulta o corrección de una cifra | {sum(1 for x in filas if x['reintento'])}/{n} |",
        f"| Consultas por pregunta: mediana (máx) | {st.median([x['consultas_hechas'] for x in filas]):.0f} "
        f"({max(x['consultas_hechas'] for x in filas)}) |",
        f"| Referencia independiente (csv.gz) igual al menú | {sum(refs)}/{len(refs)} |",
        f"| Tiempo por pregunta: mediana (mín-máx) | {st.median(tot):.1f} s ({min(tot):.1f}-{max(tot):.1f}) |",
        f"| Generación: mediana de tokens/s | {st.median(tps):.1f} |", "",
        "| Consulta esperada | Resultado correcto |", "|---|---|",
        *[f"| {c} | {a}/{b} |" for c, (a, b) in porc.items()], "",
        "## Errores", "",
        *[f"- **{x['id']}.** {x['pregunta']} → esperado `{json.dumps(x['esperado'], ensure_ascii=False)}`; "
          f"obtenido `{json.dumps(x['obtenido'], ensure_ascii=False)}`" for x in filas if not x["resultado_ok"]],
    ]
    (SALIDA / f"E5_{nombre}_resumen.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("\n".join(lineas[4:20]))


if __name__ == "__main__":
    sys.exit(main())
