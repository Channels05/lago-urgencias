# Fuentes de datos

Descargados el 26-nov-2026 desde la sección «Datos Abiertos» de https://deis.minsal.cl
(DEIS, Ministerio de Salud de Chile). Datos públicos; los egresos vienen disociados
(sin datos que identifiquen a pacientes). Los ZIP están en `datos/crudos/deis/zip/` y no se suben
al repositorio. Los SHA-256 completos están en `datos/crudos/deis/SHA256SUMS.txt`
(verificar con `sha256sum -c SHA256SUMS.txt` desde esa carpeta).

| Archivo | Tamaño | SHA-256 | URL |
|---|---|---|---|
| `AtencionesUrgencia2018.zip` | 27.9 MB | `bde35602a96bfa4b…` | https://repositoriodeis.minsal.cl/DatosAbiertos/AtencionesDeUrgencia/AtencionesUrgencia2018.zip |
| `AtencionesUrgencia2019.zip` | 29.6 MB | `66be05ec934c902b…` | https://repositoriodeis.minsal.cl/DatosAbiertos/AtencionesDeUrgencia/AtencionesUrgencia2019.zip |
| `AtencionesUrgencia2020.zip` | 44.8 MB | `9a3b46b3472f7853…` | https://repositoriodeis.minsal.cl/DatosAbiertos/AtencionesDeUrgencia/AtencionesUrgencia2020.zip |
| `AtencionesUrgencia2021.zip` | 48.7 MB | `b155913b9e0af94c…` | https://repositoriodeis.minsal.cl/DatosAbiertos/AtencionesDeUrgencia/AtencionesUrgencia2021.zip |
| `AtencionesUrgencia2022.zip` | 136.3 MB | `5114366477206bd6…` | https://repositoriodeis.minsal.cl/DatosAbiertos/AtencionesDeUrgencia/AtencionesUrgencia2022.zip |
| `AtencionesUrgencia2023.zip` | 138.9 MB | `b11e6214a3818439…` | https://repositoriodeis.minsal.cl/SistemaAtencionesUrgencia/AtencionesUrgencia2023.zip |
| `AtencionesUrgencia2024.zip` | 49.9 MB | `aabe39d2f0f121aa…` | https://repositoriodeis.minsal.cl/SistemaAtencionesUrgencia/AtencionesUrgencia2024.zip |
| `AtencionesUrgencia2025.zip` | 55.2 MB | `70f5bca9e32ed398…` | https://repositoriodeis.minsal.cl/SistemaAtencionesUrgencia/AtencionesUrgencia2025.zip |
| `EGRESOS_2018.zip` | 11.3 MB | `11ee9ab1dd76a6af…` | https://repositoriodeis.minsal.cl/DatosAbiertos/EGRESOS/EGRESOS_2018.zip |
| `EGRESOS_2019.zip` | 10.6 MB | `30b62b0dd19c9aca…` | https://repositoriodeis.minsal.cl/DatosAbiertos/EGRESOS/EGRESOS_2019.zip |
| `EGRESOS_2020.zip` | 9.1 MB | `eb869da12ff49708…` | https://repositoriodeis.minsal.cl/DatosAbiertos/EGRESOS/EGRESOS_2020.zip |
| `EGRESOS_2021.zip` | 8.2 MB | `9f11752a92402cb3…` | https://repositoriodeis.minsal.cl/DatosAbiertos/EGRESOS/EGRESOS_2021.zip |
| `EGRESOS_2022.zip` | 22.1 MB | `3a7f2d211e2985b1…` | https://repositoriodeis.minsal.cl/DatosAbiertos/EGRESOS/EGRESOS_2022.zip |
| `EGRESOS_2023.zip` | 7.9 MB | `b2db209d5751611a…` | https://repositoriodeis.minsal.cl/DatosAbiertos/EGRESOS/EGRESOS_2023.zip |
| `EGRESOS_2024.zip` | 22.1 MB | `7d5a19a3d3badf0d…` | https://repositoriodeis.minsal.cl/DatosAbiertos/EGRESOS/EGRESOS_2024.zip |
| `EGRESOS_2025.zip` | 22.8 MB | `b116a5cd4badbdaf…` | https://repositoriodeis.minsal.cl/DatosAbiertos/EGRESOS/EGRESOS_2025.zip |

Período elegido (D1): 2018-2025. Disponibilidad al 26-nov-2026: egresos de 2001 a 2025 y urgencias de
2008 a 2026 (2026 se actualiza a diario).

## Contenido y hallazgos

- **Atenciones de urgencia:** un CSV por año, separado por `;`, en latin-1. Unos 9,4 GB descomprimidos
  en total (575 MB en 2018, 1,9 GB en 2025). Una fila por establecimiento, día y causa, con totales
  por grupo de edad. Trae un diccionario `.xlsx`.
  - Códigos de causa (`IdCausa`) estables en 2018 y 2025 para lo que usa el proyecto:
    1 = total de atenciones, 2 = atenciones por causa respiratoria (J00-J98), 3-6 y 10-11 = detalle
    respiratorio, **25 = SECCIÓN 2, total de hospitalizaciones**, **7 = hospitalizaciones por causa
    respiratoria**, 27 = pacientes en espera de hospitalización, 28 = esperan menos de 12 horas.
    Hay que comprobarlo año por año con `GlosaCausa` antes de usarlo.
  - **Región:** solo 2023-2025 traen `CodigoRegion` y `NombreRegion`. Para 2018-2022 hay que asignarla
    por `IdEstablecimiento` (tabla armada con 2023-2025 o con el listado de establecimientos de datos.gob.cl).
  - Las causas y los nombres de columna cambian entre años (2025 agrega comuna y dependencia).
- **Egresos hospitalarios:** un CSV por año (`;`, latin-1), unos 2,3 GB en total, más un diccionario `.xlsx`.
  Una fila por egreso, con diagnóstico CIE-10 (`DIAG1`), región de residencia, grupo de edad y días de estada.
  - **Solo traen el año (`ANO_EGRESO`), sin fecha, mes ni semana:** la fecha se quitó al disociar.
    No sirven para medir un desfase semanal; sí para totales anuales por región y diagnóstico, y como volumen para E3.
- No hace falta descomprimir todo: Python puede leer cada CSV directo desde el ZIP, en streaming.

## Preparación (26-nov-2026)

- `herramientas/preparar_urgencias.py` → `datos/particiones/urgencias-region-anio/`: 128 particiones región-año,
  **52.101.108 filas** (formato largo, sin celdas en cero), 270 MB en csv.gz, con manifiesto PFURG1.
  - En cada año la suma de `cantidad` es igual a la suma de la columna `Total` del original (los 8 años OK).
    La columna `Total` siempre es igual a la suma de los 5 grupos de edad.
  - Región: 2023-2025 por columna; 2018-2022 por establecimiento (visto en 2023-2025) o por servicio de salud
    (prefijo del id). Ninguna fila quedó sin región. De los 75 prefijos solo uno (12) aparece en dos regiones
    (15 establecimientos en la Metropolitana, 1 en Valparaíso) y se asigna a la Metropolitana.
    Detalle en `datos/preparados/urgencias_asignacion_region.csv`.
  - Causas: 27 en 2018-2019, 40 en 2020-2024 (entran COVID y salud mental) y 41 en 2025. Los códigos que usa el
    proyecto significan lo mismo en los 8 años (solo cambia la redacción): 1 total, 2 atenciones respiratorias,
    7 hospitalizaciones respiratorias, 25 total de hospitalizaciones. Tabla en `datos/preparados/urgencias_causas_por_anio.csv`.
  - Las hospitalizaciones por grupo de causa (7, 8, 22, 23, 32, 33, 42) suman exactamente el código 25 en todos
    los años (2020: +0,08 %).
  - **Las causas 27 y 28 (pacientes en espera de cama) vienen siempre en 0** en los datos abiertos: no sirven.
- `herramientas/preparar_egresos.py` → `datos/preparados/egresos_anual_region.csv`: egresos por año, región de
  residencia y grupo (respiratorio J00-J99, influenza y neumonía J09-J18, bronquitis y bronquiolitis J20-J21, total),
  con días de estada, menores de 1 año y de 1 a 9 años.
  - Los tramos de edad cambian entre años: de 10 años en unos, de 5 años y con el primer año dividido en días y meses
    en otros. Se reconocen por su comienzo. El archivo de 2025 trae caracteres dañados de origen («mï¿½s»), así que
    las regiones se toman por código.
  - Egresos respiratorios: 9,4-9,9 % del total, salvo 2020-2021 (6,0 %, pandemia: COVID se codifica U07, no J).
