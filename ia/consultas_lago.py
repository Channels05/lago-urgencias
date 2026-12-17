"""Menú cerrado de consultas sobre el lago (Parquet en MinIO), que el asistente de IA puede pedir.

La IA nunca escribe SQL: elige una consulta de este menú y sus parámetros, y este módulo los valida y los
ejecuta con DuckDB. Así, lo que la IA puede hacer está acotado y cada respuesta sale de los datos del lago.

    python ia/consultas_lago.py      # prueba rápida: corre una consulta de cada tipo

Al iniciar, DuckDB lee las 128 particiones Parquet desde MinIO (s3://lago-urgencias/urgencias/parquet/) y arma
en memoria dos tablas chicas: totales por región, año y semana DEIS, y una serie semanal continua (semanas de
lunes a domingo según `fecha`) para medir el desfase sin cortes entre años.
"""
from __future__ import annotations

import math
import csv
import sys
import time
from datetime import timedelta
import unicodedata
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "herramientas"))
import lago  # noqa: E402

ANIOS = (2018, 2025)
REGIONES = {1: "Tarapacá", 2: "Antofagasta", 3: "Atacama", 4: "Coquimbo", 5: "Valparaíso", 6: "O'Higgins",
            7: "Maule", 8: "Biobío", 9: "La Araucanía", 10: "Los Lagos", 11: "Aysén", 12: "Magallanes",
            13: "Metropolitana", 14: "Los Ríos", 15: "Arica y Parinacota", 16: "Ñuble"}
# indicador -> (código de causa DEIS, descripción). Los códigos significan lo mismo en 2018-2025 (datos/FUENTES.md).
INDICADORES = {
    "atenciones_total": (1, "total de atenciones de urgencia"),
    "atenciones_respiratorias": (2, "atenciones de urgencia por causa respiratoria (J00-J98)"),
    "ira_alta": (10, "atenciones por infección respiratoria aguda alta, como resfrío o faringitis (J00-J06)"),
    "influenza": (4, "atenciones por influenza (J09-J11)"),
    "neumonia": (5, "atenciones por neumonía (J12-J18)"),
    "bronquitis_bronquiolitis": (3, "atenciones por bronquitis o bronquiolitis aguda (J20-J21)"),
    "crisis_obstructiva": (11, "atenciones por crisis obstructiva bronquial, como asma (J40-J46)"),
    "covid_confirmado": (30, "atenciones por COVID-19 confirmado (U07.1), desde 2020"),
    "atenciones_circulatorias": (12, "atenciones por causa del sistema circulatorio (I00-I99)"),
    "infarto": (13, "atenciones por infarto agudo al miocardio"),
    "accidente_cerebrovascular": (14, "atenciones por accidente vascular encefálico"),
    "traumatismos": (18, "atenciones por traumatismos y envenenamientos (S00-T98)"),
    "accidentes_transito": (19, "atenciones por accidentes de tránsito"),
    "diarrea": (29, "atenciones por diarrea aguda (A00-A09)"),
    "salud_mental": (36, "atenciones por trastornos mentales (F00-F99), desde 2020"),
    "cirugias_urgencia": (24, "cirugías de urgencia"),
    "hospitalizaciones_total": (25, "total de hospitalizaciones desde urgencia"),
    "hospitalizaciones_respiratorias": (7, "hospitalizaciones desde urgencia por causa respiratoria"),
    "hospitalizaciones_circulatorias": (22, "hospitalizaciones desde urgencia por causa circulatoria"),
    "hospitalizaciones_traumatismos": (23, "hospitalizaciones desde urgencia por traumatismos y envenenamientos"),
    "hospitalizaciones_covid": (32, "hospitalizaciones desde urgencia por COVID-19 confirmado, desde 2020"),
    "hospitalizaciones_salud_mental": (42, "hospitalizaciones desde urgencia por trastornos mentales, desde 2020"),
}
# Indicadores que el DEIS empezó a registrar después de 2018 (datos/FUENTES.md: COVID y salud mental entran en 2020).
DESDE = {"covid_confirmado": 2020, "salud_mental": 2020, "hospitalizaciones_covid": 2020,
         "hospitalizaciones_salud_mental": 2020}
GRUPOS_EDAD = ["menor de 1", "1 a 4", "5 a 14", "15 a 64", "65 y más"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]
CONSULTAS = {
    "total": "suma de un indicador en una región (o todo el país) y un rango de años, con el detalle por año",
    "peak_semanal": "semana DEIS con el valor más alto de un indicador en una región (o el país) y un año",
    "ranking_regiones": "las n regiones con más (o menos) de un indicador en un rango de años",
    "razon_hospitalizacion": "hospitalizaciones respiratorias por cada 100 atenciones respiratorias, por año",
    "desfase": "correlación entre atenciones respiratorias de una semana y hospitalizaciones respiratorias "
               "0 a 4 semanas después, en una región (o el país) y un rango de años",
    "comparar_anios": "un indicador en dos años (anio_desde y anio_hasta) y su variación porcentual, en una región "
                      "o el país; también para «antes y después de la pandemia» o «cuánto subió/bajó»",
    "comparar_regiones": "un indicador en dos regiones (region y region_2) en un rango de años",
    "por_edad": "cómo se reparte un indicador por grupo de edad (menor de 1, 1 a 4, 5 a 14, 15 a 64, 65 y más)",
    "por_establecimiento": "cómo se reparte un indicador por tipo de establecimiento (Hospital, SAPU, SAR, SUR, CEAR)",
    "por_mes": "promedio mensual de un indicador: en qué meses hay más o menos (estacionalidad, invierno)",
    "proporcion": "qué porcentaje del total de atenciones de urgencia representa un indicador, por año",
    "plan_invierno": "qué hacer o cómo prepararse para el próximo invierno o la próxima temporada respiratoria: "
                     "cuándo empieza el alza, cuándo es el peak, cuánto sube, qué causas, edades y regiones suben más "
                     "y cuánto después llegan las hospitalizaciones (en una región o el país)",
    "sobre_el_proyecto": "preguntas sobre este proyecto o este panel: de qué se trata, qué datos tiene, cómo funciona "
                         "el asistente o qué se le puede preguntar",
    "fuera_de_alcance": "la pregunta no se puede responder con estas consultas",
}
# temas de sobre_el_proyecto (cada uno tiene un texto fijo en ia/asistente.py: AYUDA)
TEMAS_PROYECTO = {
    "proyecto": "de qué se trata el proyecto o para qué sirve",
    "datos": "qué datos tiene el lago, de dónde vienen, qué años, regiones o indicadores",
    "funcionamiento": "cómo funciona el asistente, la IA, el lago o el clúster",
    "ejemplos": "qué se le puede preguntar",
    "utilidad": "para qué sirve esta información, qué se podría prevenir o planificar con ella, por qué importa",
}


class ErrorConsulta(ValueError):
    """Parámetros inválidos: la consulta no se ejecuta."""


def sin_tildes(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def codigo_region(nombre: str | None) -> int | None:
    """None = todo el país. Acepta el nombre canónico con o sin tildes."""
    if nombre is None or sin_tildes(nombre) in ("todas", "pais", "chile", "todo el pais", ""):
        return None
    for cod, canon in REGIONES.items():
        if sin_tildes(nombre) == sin_tildes(canon):
            return cod
    raise ErrorConsulta(f"región desconocida: {nombre!r}")


class Lago:
    def __init__(self, fuente: str = "minio"):
        t0 = time.perf_counter()
        self.db = duckdb.connect()
        if fuente == "minio":
            env = lago.leer_env()
            self.db.execute("LOAD httpfs")
            self.db.execute(f"""CREATE SECRET (TYPE s3, KEY_ID '{env['MINIO_ROOT_USER']}',
                SECRET '{env['MINIO_ROOT_PASSWORD']}', ENDPOINT '{lago.ENDPOINT.split('//')[1]}',
                URL_STYLE 'path', USE_SSL false, REGION 'us-east-1')""")
            ruta = f"s3://{lago.BUCKET}/urgencias/parquet/region-anio/*.parquet"
        else:  # copia local, para trabajar sin MinIO
            ruta = str(RAIZ / "datos" / "particiones" / "urgencias-region-anio-parquet" / "*.parquet").replace("\\", "/")
        causas = ",".join(str(c) for c, _ in INDICADORES.values())
        # detalle: por región, semana, mes, causa, grupo de edad y tipo de establecimiento (~2,4 M filas).
        self.db.execute(f"""CREATE TABLE detalle AS
            SELECT codigo_region, anio, semana, date_trunc('week', fecha)::DATE AS lunes, month(fecha)::TINYINT AS mes,
                   id_causa, grupo_edad, tipo_establecimiento AS tipo, sum(cantidad)::BIGINT AS cantidad
            FROM read_parquet('{ruta}') WHERE id_causa IN ({causas}) GROUP BY ALL""")
        self.db.execute("""CREATE TABLE base AS SELECT codigo_region, anio, semana, lunes, id_causa,
            sum(cantidad)::BIGINT AS cantidad FROM detalle GROUP BY ALL""")
        self.segundos_carga = time.perf_counter() - t0
        self.fuente = fuente

    # ---------- validación ----------
    @staticmethod
    def _anios(p: dict) -> tuple[int, int]:
        d, h = p.get("anio_desde"), p.get("anio_hasta")
        d = ANIOS[0] if d is None else int(d)
        h = d if h is None else int(h)
        if not (ANIOS[0] <= d <= h <= ANIOS[1]):
            raise ErrorConsulta(f"años fuera de rango o invertidos: {d}-{h} (hay datos de {ANIOS[0]} a {ANIOS[1]})")
        return d, h

    @staticmethod
    def _indicador(p: dict) -> tuple[str, int]:
        ind = p.get("indicador") or "atenciones_total"  # «las urgencias», sin causa: el total
        if ind not in INDICADORES:
            raise ErrorConsulta(f"indicador desconocido: {ind!r}")
        return ind, INDICADORES[ind][0]

    def ejecutar(self, consulta: str, p: dict) -> dict:
        if consulta not in CONSULTAS:
            raise ErrorConsulta(f"consulta desconocida: {consulta!r}")
        nota = None
        desde = DESDE.get(p.get("indicador")) if consulta not in ("razon_hospitalizacion", "desfase") else None
        if desde:                                   # indicador que no existe en los primeros años
            d, h = self._anios(p)
            if h < desde:
                raise ErrorConsulta(f"{p['indicador']} solo existe desde {desde}")
            if d < desde and consulta != "comparar_anios":
                p = {**p, "anio_desde": desde, "anio_hasta": h}
                nota = f"este indicador existe desde {desde}: se usaron los años {desde}-{h}"
            elif d < desde:
                raise ErrorConsulta(f"{p['indicador']} solo existe desde {desde}: no se puede comparar con {d}")
        if p.get("indicador") == "accidentes_transito":
            nota = ("La Araucanía registra como accidente de tránsito cerca del 70 % de sus traumatismos (2,8 % en el "
                    "resto del país en 2024): es una forma distinta de registrar, no es comparable con otras regiones")
        if nota and consulta not in ("fuera_de_alcance", "sobre_el_proyecto"):
            r = getattr(self, "_" + consulta)(p)
            r["nota"] = nota + ("; " + r["nota"] if r.get("nota") else "")
            return r
        if consulta == "fuera_de_alcance":
            return {"consulta": consulta}
        if consulta == "sobre_el_proyecto":
            tema = p.get("tema") if p.get("tema") in TEMAS_PROYECTO else "proyecto"
            return {"consulta": consulta, "tema": tema}
        return getattr(self, "_" + consulta)(p)

    # ---------- consultas ----------
    def _donde(self, cod: int | None, causa: int, d: int, h: int) -> str:
        r = "" if cod is None else f" AND codigo_region = {cod}"
        return f"id_causa = {causa} AND anio BETWEEN {d} AND {h}{r}"

    def _total(self, p: dict) -> dict:
        ind, causa = self._indicador(p)
        d, h = self._anios(p)
        cod = codigo_region(p.get("region"))
        filas = self.db.execute(f"SELECT anio, sum(cantidad) FROM base WHERE {self._donde(cod, causa, d, h)} "
                                "GROUP BY anio ORDER BY anio").fetchall()
        return {"consulta": "total", "indicador": ind, "region": REGIONES.get(cod, "todo el país"),
                "anio_desde": d, "anio_hasta": h, "total": sum(v for _, v in filas),
                "por_anio": {a: v for a, v in filas}}

    def _peak_semanal(self, p: dict) -> dict:
        ind, causa = self._indicador(p)
        d, _ = self._anios({"anio_desde": p.get("anio_desde"), "anio_hasta": p.get("anio_desde")})
        cod = codigo_region(p.get("region"))
        filas = self.db.execute(f"SELECT semana, sum(cantidad) v FROM base WHERE {self._donde(cod, causa, d, d)} "
                                "GROUP BY semana ORDER BY v DESC, semana").fetchall()
        total = sum(v for _, v in filas)
        return {"consulta": "peak_semanal", "indicador": ind, "region": REGIONES.get(cod, "todo el país"), "anio": d,
                "semana_maxima": filas[0][0], "valor_maximo": filas[0][1], "total_anio": total,
                "promedio_semanal": round(total / len(filas), 1)}

    def _ranking_regiones(self, p: dict) -> dict:
        ind, causa = self._indicador(p)
        d, h = self._anios(p)
        n = int(p.get("n") or 5)
        if not 1 <= n <= 16:
            raise ErrorConsulta(f"n debe estar entre 1 y 16 (llegó {n})")
        orden = "ASC" if p.get("orden") == "menos" else "DESC"
        filas = self.db.execute(f"SELECT codigo_region, sum(cantidad) v FROM base WHERE {self._donde(None, causa, d, h)} "
                                f"GROUP BY 1 ORDER BY v {orden}, 1 LIMIT {n}").fetchall()
        return {"consulta": "ranking_regiones", "indicador": ind, "anio_desde": d, "anio_hasta": h,
                "orden": "menos" if orden == "ASC" else "mas",
                "ranking": [{"puesto": i, "region": REGIONES[c], "total": v} for i, (c, v) in enumerate(filas, 1)],
                "nota": "cifras absolutas: no están divididas por población"}

    def _razon_hospitalizacion(self, p: dict) -> dict:
        d, h = self._anios(p)
        cod = codigo_region(p.get("region"))
        r = "" if cod is None else f" AND codigo_region = {cod}"
        filas = self.db.execute(f"""SELECT anio, sum(cantidad) FILTER (WHERE id_causa = 2),
                sum(cantidad) FILTER (WHERE id_causa = 7) FROM base
                WHERE anio BETWEEN {d} AND {h}{r} GROUP BY anio ORDER BY anio""").fetchall()
        por = {a: {"atenciones_respiratorias": at, "hospitalizaciones_respiratorias": ho,
                   "por_cada_100": round(100 * ho / at, 2)} for a, at, ho in filas}
        at, ho = sum(x[1] for x in filas), sum(x[2] for x in filas)
        return {"consulta": "razon_hospitalizacion", "region": REGIONES.get(cod, "todo el país"), "anio_desde": d,
                "anio_hasta": h, "por_cada_100": round(100 * ho / at, 2), "por_anio": por}

    def _desfase(self, p: dict) -> dict:
        d, h = self._anios(p)
        cod = codigo_region(p.get("region"))
        r = "" if cod is None else f" AND codigo_region = {cod}"
        # Serie continua por semana de lunes a domingo; se quitan la primera y la última de todo el lago, que pueden
        # venir cortadas (mismo criterio que herramientas/analizar_desfase.py).
        serie = self.db.execute(f"""SELECT lunes, sum(cantidad) FILTER (WHERE id_causa = 2),
                sum(cantidad) FILTER (WHERE id_causa = 7) FROM base
                WHERE year(lunes + 3) BETWEEN {d} AND {h}{r} AND lunes > (SELECT min(lunes) FROM base)
                AND lunes < (SELECT max(lunes) FROM base) GROUP BY lunes ORDER BY lunes""").fetchall()
        at = [float(x[1] or 0) for x in serie]
        ho = [float(x[2] or 0) for x in serie]
        if len(at) < 20:
            raise ErrorConsulta("muy pocas semanas para calcular el desfase")
        n = len(at) - 4                              # las mismas semanas en todos los desfases, para poder compararlos
        corr = {k: round(pearson(at[:n], ho[k:k + n]), 3) for k in range(0, 5)}
        mejor = max(corr, key=corr.get)
        ic = self._intervalos_desfase(REGIONES.get(cod, "todo el país"), d, h) if mejor else {}
        nota = "correlación de Pearson; no prueba causalidad"
        if mejor and corr[mejor] - corr[0] < 0.05:
            nota += ("; las dos series suben casi al mismo tiempo: la relación es casi igual de fuerte en la misma semana")
            clara = ic.get("una_semana_despues_supera_claramente_a_la_misma_semana")
            if clara is True:      # el aviso tiene que calzar con el IC, o la IA concluye lo contrario
                nota += (f", pero la ventaja de esperar {mejor} semana(s) es pequeña y clara: sí hay una anticipación, "
                         "aunque poca")
            elif clara is False:
                nota += ("; la ventaja de esperar no se distingue de cero: en la práctica no hay anticipación clara")
            else:
                nota += ", así que lo que se puede anticipar es poco"
        return {"consulta": "desfase", "region": REGIONES.get(cod, "todo el país"), "anio_desde": d, "anio_hasta": h,
                "semanas_analizadas_en_la_serie": len(at), "correlacion_por_desfase": corr, "desfase_mas_alto": mejor,
                "correlacion_mas_alta": corr[mejor], "correlacion_en_la_misma_semana": corr[0], **ic, "nota": nota}

    @staticmethod
    def _intervalos_desfase(region: str, d: int, h: int) -> dict:
        """IC 95 % ya calculados por herramientas/analizar_desfase.py, si existen para esa región y esos años."""
        ruta = RAIZ / "resultados" / "salud" / "desfase_regiones.csv"
        if not ruta.exists():
            return {}
        with ruta.open(encoding="utf-8") as f:
            x = next((x for x in csv.DictReader(f) if x["region"] == region and x["periodo"] == f"{d}-{h}"), None)
        if x is None:
            return {}
        return {"correlacion_mas_alta_ic95": [float(x["ic_inf"]), float(x["ic_sup"])],
                "una_semana_despues_supera_claramente_a_la_misma_semana": float(x["dif_inf"]) > 0}


    # ---------- consultas ampliadas ----------
    def _valor(self, causa: int, cod: int | None, d: int, h: int) -> int:
        return int(self.db.execute(f"SELECT coalesce(sum(cantidad), 0) FROM base WHERE {self._donde(cod, causa, d, h)}"
                                   ).fetchone()[0])

    def _comparar_anios(self, p: dict) -> dict:
        ind, causa = self._indicador(p)
        a, b = self._anios(p)
        if a == b:
            raise ErrorConsulta("para comparar hacen falta dos años distintos (anio_desde y anio_hasta)")
        cod = codigo_region(p.get("region"))
        va, vb = self._valor(causa, cod, a, a), self._valor(causa, cod, b, b)
        return {"consulta": "comparar_anios", "indicador": ind, "region": REGIONES.get(cod, "todo el país"),
                "anio_a": a, "valor_a": va, "anio_b": b, "valor_b": vb, "diferencia": vb - va,
                "variacion_porcentual": round(100 * (vb - va) / va, 1) if va else None}

    def _comparar_regiones(self, p: dict) -> dict:
        ind, causa = self._indicador(p)
        d, h = self._anios(p)
        c1, c2 = codigo_region(p.get("region")), codigo_region(p.get("region_2"))
        if c1 is None or c2 is None or c1 == c2:
            raise ErrorConsulta("para comparar hacen falta dos regiones distintas (region y region_2); para ver qué regiones tienen más o menos, usa ranking_regiones")
        v1, v2 = self._valor(causa, c1, d, h), self._valor(causa, c2, d, h)
        return {"consulta": "comparar_regiones", "indicador": ind, "anio_desde": d, "anio_hasta": h,
                "region": REGIONES[c1], "valor_region": v1, "region_2": REGIONES[c2], "valor_region_2": v2,
                "veces": round(v1 / v2, 2) if v2 else None, "nota": "cifras absolutas: no están divididas por población"}

    def _reparto(self, p: dict, columna: str, orden: list[str] | None) -> tuple[str, int | None, int, int, list]:
        ind, causa = self._indicador(p)
        d, h = self._anios(p)
        cod = codigo_region(p.get("region"))
        filas = self.db.execute(f"SELECT {columna}, sum(cantidad) FROM detalle WHERE {self._donde(cod, causa, d, h)} "
                                f"GROUP BY 1 ORDER BY 2 DESC").fetchall()
        total = sum(v for _, v in filas) or 1
        if orden:
            filas.sort(key=lambda x: orden.index(x[0]) if x[0] in orden else 99)
        return ind, cod, d, h, [{"grupo": g, "total": int(v), "porcentaje": round(100 * v / total, 1)} for g, v in filas]

    def _por_edad(self, p: dict) -> dict:
        ind, cod, d, h, grupos = self._reparto(p, "grupo_edad", GRUPOS_EDAD)
        mayor = max(grupos, key=lambda x: x["total"])
        return {"consulta": "por_edad", "indicador": ind, "region": REGIONES.get(cod, "todo el país"), "anio_desde": d,
                "anio_hasta": h, "por_grupo_de_edad": grupos, "grupo_con_mas": mayor["grupo"],
                "nota": "cifras absolutas: cada grupo de edad tiene distinta población"}

    def _por_establecimiento(self, p: dict) -> dict:
        ind, cod, d, h, tipos = self._reparto(p, "tipo", None)
        return {"consulta": "por_establecimiento", "indicador": ind, "region": REGIONES.get(cod, "todo el país"),
                "anio_desde": d, "anio_hasta": h, "por_tipo_de_establecimiento": tipos, "tipo_con_mas": tipos[0]["grupo"],
                "nota": "SAPU = servicio de atención primaria de urgencia; SAR = servicio de alta resolución; "
                        "SUR = servicio de urgencia rural"}

    def _por_mes(self, p: dict) -> dict:
        ind, causa = self._indicador(p)
        d, h = self._anios(p)
        cod = codigo_region(p.get("region"))
        filas = self.db.execute(f"""SELECT mes, round(avg(v)) FROM (SELECT anio, mes, sum(cantidad) v FROM detalle
            WHERE {self._donde(cod, causa, d, h)} GROUP BY 1, 2) GROUP BY 1 ORDER BY 1""").fetchall()
        meses = [{"mes": MESES[m - 1], "promedio": int(v)} for m, v in filas]
        alto, bajo = max(meses, key=lambda x: x["promedio"]), min(meses, key=lambda x: x["promedio"])
        return {"consulta": "por_mes", "indicador": ind, "region": REGIONES.get(cod, "todo el país"), "anio_desde": d,
                "anio_hasta": h, "promedio_por_mes": meses, "mes_con_mas": alto["mes"], "mes_con_menos": bajo["mes"],
                "nota": "promedio de cada mes en los años elegidos, según la fecha de atención"}

    def _proporcion(self, p: dict) -> dict:
        ind, causa = self._indicador(p)
        if causa == 1:
            raise ErrorConsulta("elige un indicador distinto del total para calcular su porcentaje")
        d, h = self._anios(p)
        cod = codigo_region(p.get("region"))
        r = "" if cod is None else f" AND codigo_region = {cod}"
        filas = self.db.execute(f"""SELECT anio, sum(cantidad) FILTER (WHERE id_causa = {causa}),
                sum(cantidad) FILTER (WHERE id_causa = 1) FROM base
                WHERE anio BETWEEN {d} AND {h}{r} GROUP BY anio ORDER BY anio""").fetchall()
        x, tot = sum(f[1] or 0 for f in filas), sum(f[2] or 0 for f in filas)
        return {"consulta": "proporcion", "indicador": ind, "region": REGIONES.get(cod, "todo el país"),
                "anio_desde": d, "anio_hasta": h, "porcentaje_del_total_de_atenciones": round(100 * x / tot, 1),
                "por_anio": {a: round(100 * (v or 0) / t_, 1) for a, v, t_ in filas if t_}}

    # ---------- plan para el invierno ----------
    INVIERNO = (2022, 2025)   # temporadas después de la pandemia (2020-2021 tuvieron un invierno atípico)
    CAUSAS_RESP = ["influenza", "neumonia", "bronquitis_bronquiolitis", "ira_alta", "crisis_obstructiva",
                   "covid_confirmado"]

    def _plan_invierno(self, p: dict) -> dict:
        d, h = self.INVIERNO
        cod = codigo_region(p.get("region"))
        r = "" if cod is None else f" AND codigo_region = {cod}"
        semanas = self.db.execute(f"""SELECT lunes, year(lunes + 3) a, sum(cantidad) FILTER (WHERE id_causa = 2) ate,
                sum(cantidad) FILTER (WHERE id_causa = 7) hos FROM base
                WHERE year(lunes + 3) BETWEEN {d} AND {h}{r} GROUP BY lunes ORDER BY lunes""").fetchall()
        temporadas = []
        for anio in range(d, h + 1):
            s = [(l, at or 0, ho or 0) for l, a, at, ho in semanas if a == anio]
            verano = [x for x in s if (x[0] + timedelta(days=3)).month <= 3]
            base_at = sum(x[1] for x in verano) / len(verano)
            base_ho = sum(x[2] for x in verano) / len(verano)
            invierno = [x for x in s if 4 <= (x[0] + timedelta(days=3)).month <= 9]   # temporada: abril a septiembre
            pico = max(invierno, key=lambda x: x[1])
            pico_ho = max(invierno, key=lambda x: x[2])
            pico_anio = max(s, key=lambda x: x[1])
            inicio = next((x for x in s if (x[0] + timedelta(days=3)).month >= 3 and x[1] >= 1.3 * base_at
                           and x[0] < pico[0]), pico)
            temporadas.append({"anio": anio, "inicio_alza": fecha(inicio[0]), "peak_atenciones": fecha(pico[0]),
                               "peak_hospitalizaciones": fecha(pico_ho[0]), "atenciones_semana_peak": int(pico[1]),
                               "veces_sobre_verano": round(pico[1] / base_at, 1),
                               "hospitalizaciones_veces_sobre_verano": round(pico_ho[2] / base_ho, 1),
                               "semanas_entre_alza_y_peak": (pico[0] - inicio[0]).days // 7})
            if pico_anio[1] > pico[1]:
                temporadas[-1]["semana_mas_alta_del_anio_fuera_del_invierno"] = fecha(pico_anio[0])
        # causas, edades y (si es el país) regiones: invierno (junio-julio) frente a verano (enero-febrero)
        def razon(grupo: str, donde: str) -> list:
            return self.db.execute(f"""SELECT {grupo}, sum(cantidad) FILTER (WHERE mes IN (6, 7)) inv,
                    sum(cantidad) FILTER (WHERE mes IN (1, 2)) ver FROM detalle
                    WHERE anio BETWEEN {d} AND {h}{r} AND {donde} GROUP BY 1""").fetchall()
        cod_ind = {INDICADORES[c][0]: c for c in self.CAUSAS_RESP}
        causas = sorted(({"causa": INDICADORES[cod_ind[c]][1].split(" (")[0].replace("atenciones por ", ""),
                          "veces_invierno_sobre_verano": round(i / v, 1), "atenciones_junio_julio": int(i)}
                         for c, i, v in razon("id_causa", f"id_causa IN ({','.join(map(str, cod_ind))})") if v),
                        key=lambda x: -x["veces_invierno_sobre_verano"])
        edades = sorted(({"grupo": g, "veces_invierno_sobre_verano": round(i / v, 1)}
                         for g, i, v in razon("grupo_edad", "id_causa = 2") if v and g in GRUPOS_EDAD),
                        key=lambda x: -x["veces_invierno_sobre_verano"])
        res = {"consulta": "plan_invierno", "region": REGIONES.get(cod, "todo el país"), "anio_desde": d,
               "anio_hasta": h, "temporadas": temporadas, "causas_que_mas_suben": causas[:3],
               "edades_que_mas_suben": edades[:2]}
        if cod is None:
            regiones = sorted(({"region": REGIONES[c], "veces_invierno_sobre_verano": round(i / v, 1)}
                               for c, i, v in razon("codigo_region", "id_causa = 2") if v),
                              key=lambda x: -x["veces_invierno_sobre_verano"])
            res["regiones_que_mas_suben"] = regiones[:3]
        lag = self._desfase({"region": p.get("region"), "anio_desde": d, "anio_hasta": h})
        res["hospitalizaciones_llegan_semanas_despues"] = lag["desfase_mas_alto"]
        res["correlacion"] = lag["correlacion_mas_alta"]
        res["nota"] = ("patrón de los inviernos 2022-2025 (sin 2020-2021, atípicos por la pandemia); describe lo que "
                       "pasó, no garantiza el próximo invierno; «veces» compara contra el verano de cada año, así que "
                       "no depende del tamaño de la población")
        return res


def fecha(lunes) -> str:
    """Semana DEIS aproximada como texto: «semana del 23 de mayo»."""
    return f"{lunes.day} de {MESES[lunes.month - 1]}"


def pearson(x: list[float], y: list[float]) -> float:
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return sxy / (sx * sy) if sx and sy else float("nan")


if __name__ == "__main__":
    lg = Lago()
    print(f"Lago cargado desde {lg.fuente} en {lg.segundos_carga:.1f} s")
    for c, p in [("total", {"indicador": "hospitalizaciones_respiratorias", "region": "Biobio", "anio_desde": 2024}),
                 ("peak_semanal", {"indicador": "atenciones_respiratorias", "region": "todas", "anio_desde": 2023}),
                 ("ranking_regiones", {"indicador": "hospitalizaciones_respiratorias", "anio_desde": 2025, "n": 3}),
                 ("razon_hospitalizacion", {"region": "Metropolitana", "anio_desde": 2019, "anio_hasta": 2021}),
                 ("desfase", {"region": "Ñuble", "anio_desde": 2018, "anio_hasta": 2025})]:
        t = time.perf_counter()
        print(c, lg.ejecutar(c, p), f"({1000 * (time.perf_counter() - t):.0f} ms)")
