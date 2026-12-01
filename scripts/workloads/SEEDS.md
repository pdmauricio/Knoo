# Semillas y Parámetros de Workloads

Todos los archivos de operaciones fueron generados con `scripts/generar_workloads.py`
usando semillas fijas para garantizar que las **tres variantes** del benchmark ejecuten
exactamente las mismas operaciones.

| Workload | Archivo | Semilla | Cantidad | Descripción |
| :--- | :--- | :---: | :---: | :--- |
| W1 | `W1_existentes.csv` | `1001` | 10,000 | Claves existentes muestreadas de D2 |
| W2 | `W2_ausentes.csv` | `2002` | 10,000 | Claves ausentes en el rango `[1..4N]` |
| W3 | `W3_nuevas.csv` | `3003` | 10 % de N | Claves nuevas (no presentes en D2) en `[1..4N]` |
| W4 | `W4_rangos.csv` | `4004` | 1,000 | Rangos `[valor_min, valor_max]` de ancho 400 (~100 resultados) |
| D3 Zipf | `D3_zipf_consultas.csv` | `5005` | 10,000 | Consultas con distribución Zipf (`alpha = 1.5`) sobre D3 |

> Dataset base generado con `scripts/generate_datasets.py` (`SEED = 42`, `ZIPF_PARAMETER = 1.5`).
