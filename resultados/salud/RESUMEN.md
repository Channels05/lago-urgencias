# Resultado de salud: ¿las atenciones respiratorias anticipan las hospitalizaciones?

14-dic-2026. Parquet local, 416 semanas (08-01-2018 a 28-12-2025). 33.539.325 atenciones y 574.921 hospitalizaciones.
Pearson con desfase de 0 a 4 semanas; IC 95 % por bootstrap de bloques de 8 semanas, 2.000 réplicas, semilla 7.

**Respuesta:** se mueven casi juntas. Hay una anticipación, pero es débil y de alrededor de una semana.

- **Todo el país:** 0,831 en la misma semana y 0,853 una semana después (IC 0,792 a 0,897). Diferencia 0,022 (IC 0,004 a 0,041).
- **Por región:** el máximo cae en 1 semana en 11 de 16, pero la diferencia solo se distingue de 0 en Metropolitana, Ñuble y Maule.
- **Por rangos (Spearman):** la diferencia no se distingue de 0 en ninguna región ni en el país.
- **Cambios semana a semana:** el máximo queda en 0 en todas.
- **65 años y más** (42 % de las hospitalizaciones): desfase 0, correlación 0,954.
- **Pandemia (2020-2021):** desfase 0 en el país y en 13 de 16 regiones.
- **Pronóstico:** sumar las atenciones baja el error a 1 semana en 8,5 % (mejora en los 8 años) y a 4 semanas en 2,9 %.
- **Hipótesis descartada:** que el desfase saliera de la mezcla de edades. Simulando sin desfase, el máximo queda en 0.

**Datos atípicos:** Antofagasta, Magallanes, Tarapacá y O'Higgins tienen días con registros muy altos (p. ej. 282
hospitalizaciones en un hospital de Antofagasta el 20-nov-2019), que bajan su correlación de Pearson.

Archivos: `desfase_regiones.csv` (también por período), `desfase_bloques.csv`, `desfase_edades.csv`, `desfase_cambios.csv`,
`desfase_dias.csv`, `desfase_rangos.csv`, `pronostico.csv`, `peaks_invierno.csv`, `series_semanales.csv`, `consola.txt`.
Gráficos: `resultados/graficos/S1_*.png`.
