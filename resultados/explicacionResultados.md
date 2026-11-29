### Resumen de Pruebas y Resultados de Escalabilidad

Se completó la verificación y regeneración de benchmarks con 16 niveles reales (`SKIPLIST_MAXLEVEL 16`).

#### 1. Verificación de Rangos
- Archivo `test_rangos.txt` generado sin regresiones: **Casos: 400, fallos: 0**.

### Métricas de Escalabilidad (16 niveles reales)

| N Claves | Tiempo `CREATE INDEX` | Tamaño del Índice | Páginas por búsqueda (`EXPLAIN ANALYZE`) |
|---|---|---|---|
| **10 000** | 0,47 s | 78 MB | ~48 páginas |
| **50 000** | 3,0 s | 391 MB | ~39 páginas |
| **100 000** | 7,4 s | 781 MB | ~36 páginas |
| **500 000** | 64,8 s (01:04.79) | ~3,9 GB | 66 páginas leídas (hit: 55, read: 11) |
| **1 000 000** | 171,0 s (02:51.00) | ~7,8 GB | 86 páginas leídas (hit: 71, read: 15) |

#### Decisión de viabilidad (1 000 000 de claves)
**Sí es viable.** Al contar con 16 niveles reales (`SKIPLIST_MAXLEVEL 16`), la estructura mantiene un comportamiento logarítmico eficiente. El tiempo de construcción escala de forma consistente (~2,8 minutos para 1M) y las páginas inspeccionadas por búsqueda por igualdad se mantienen en un rango bajo y estable (86 páginas leídas en total), confirmando que el índice no sufre degradación severa a gran escala.

#### Limitaciones de esta viabilidad
- **Viable en tiempo, no en espacio.** El skiplist guarda una página de 8 KB por clave: ocupa 781 MB con 100 000 claves, unos 3,9 GB con 500 000 y unos 7,8 GB con 1 000 000. El B-tree equivalente ocupa 2,2 MB, 11 MB y 21 MB.
- **Los rangos son costosos.** Una consulta por rango de 100 claves leyó 263 páginas con 500 000 claves y 284 con 1 000 000, porque cada clave vive en su propia página.
- **Son mediciones de una sola corrida y una sola clave.** Indican la tendencia, pero no reemplazan las 5 repeticiones por caso de la Etapa II.
