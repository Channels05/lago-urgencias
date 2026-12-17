# Experimentos

| Exp. | Script | Necesita el clúster | Salida |
|---|---|---|---|
| E1 Formato | `E1_formato/experimento_e1.py` | Solo nodo1 (`--sin-vm` para omitirlo) | `resultados/E1_formato.csv` |
| E2 Granularidad | `E2_granularidad/experimento_e2.py` | Sí | `resultados/E2_particionado.csv`, `E2_cluster.jsonl` |
| E3 Motores y escalamiento | `E3_motores/medir_definitivo.py` (después `speedup.py` y `graficar.py`) | Sí, desplegado con los 8 años | `resultados/E3_cluster_definitivo.jsonl`, `E3_motores.csv`, `E3_speedup.md` |
| E4 Fallas | `E4_fallas/experimento_e4.py` | Sí | `resultados/E4_fallas.jsonl` |
| E5 Asistente con IA | `ia/evaluar.py` | No (MinIO y Ollama) | `resultados/ia/E5_*` |

Después de medir:

```powershell
python herramientas/analizar_experimentos.py
```

Escribe `resultados/E*_resumen.md` y `.csv` y los gráficos en `resultados/graficos/`.

Antes de cada serie:
1. Encender el clúster: `.\cluster\iniciar_cluster.ps1 -SinVentana`.
2. Registrar el entorno: `python herramientas/registrar_entorno.py`.
3. **Enchufar el notebook** y usar el plan «Alto rendimiento». Anotar el estado en
   `resultados/condiciones_medicion.jsonl`.

Los parámetros (repeticiones, timeout, momento de la falla, granularidades) son los
valores de `DECISIONES.md`. Si cambias alguno, vuelve a correr el experimento.
