# E3 — Speedup del clúster con 52,1 millones de filas

- **Speedup con 2 workers: 1,60** (mediana 248,0 s con 1 worker y 155,4 s con 2). Eficiencia 0,80.
- Por pareja va de 1,28 a 1,78; 3 de 5 llegan a la meta de 1,5. Media geométrica 1,56, IC 95 % 1,31 a 1,87.
- Filas por segundo de cada worker (medianas): 210 mil solo y 168 mil cuando trabajan los dos.

| Pareja | 1 worker (s) | 2 workers (s) | Speedup | Hilos ajenos (1 / 2 workers) | CPU % nominal (1 / 2 workers) |
|---|---|---|---|---|---|
| 1 | 201,4 | 116,1 | 1,73 | 0,9 / 0,2 | 157 / 147 |
| 2 | 248,0 | 175,4 | 1,41 | 1,6 / 3,7 | 128 / 100 |
| 3 | 227,5 | 178,0 | 1,28 | 0,6 / 1,2 | 148 / 126 |
| 4 | 258,8 | 155,4 | 1,67 | 1,1 / 1,1 | 147 / 135 |
| 5 | 273,5 | 153,8 | 1,78 | 1,4 / 1,0 | 144 / 132 |

El notebook no estuvo libre de otros programas: en la pareja 2 ocuparon casi 4 de los 8 hilos durante la corrida con 2 workers. No se descartó ninguna corrida, porque elegir cuáles sacar después de ver los tiempos sesgaría el resultado.
