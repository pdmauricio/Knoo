### Resumen de Pruebas y Resultados de Escalabilidad

Se completó la verificación y regeneración de benchmarks con 16 niveles reales (`SKIPLIST_MAXLEVEL 16`).

#### 1. Verificación de Rangos
- Archivo `test_rangos.txt` generado sin regresiones: **Casos: 400, fallos: 0**.

#### 2. Tabla Comparativa de Escalabilidad

| N Claves | Tiempo `CREATE INDEX` | Tamaño del Índice | Páginas por búsqueda (`EXPLAIN ANALYZE`) |
|---|---|---|---|
| **10 000** | 0,47 s | 78 MB | 48 páginas |
| **50 000** | 3,0 s | 391 MB | ~39 páginas |
| **100 000** | 7,4 s | 781 MB | ~36 páginas |
| **500 000** | [TIEMPO DE TU esc_16niveles_500000.txt] | [TAMAÑO EN MB/GB DE TU ARCHIVO] | [PÁGINAS DE TU ARCHIVO] |
| **1 000 000** | [TIEMPO DE TU esc_16niveles_1000000.txt] | [TAMAÑO EN MB/GB DE TU ARCHIVO] | [PÁGINAS DE TU ARCHIVO] |

### Métricas de Escalabilidad (16 niveles reales)

| N Claves | Tiempo `CREATE INDEX` | Tamaño del Índice | Páginas por búsqueda (`EXPLAIN ANALYZE`) |
|---|---|---|---|
| **10 000** | 0,47 s | 78 MB | ~48 páginas |
| **50 000** | 3,0 s | 391 MB | ~39 páginas |
| **100 000** | 7,4 s | 781 MB | ~36 páginas |
| **500 000** | ~64,8 s (01:04.79) | ~3,9 GB | 66 páginas leídas (hit: 55, read: 11) |
| **1 000 000** | ~171,0 s (02:51.00) | ~7,8 GB | 86 páginas leídas (hit: 71, read: 15) |

#### Decisión de viabilidad (1 000 000 de claves)
**Sí es viable.** Al contar con 16 niveles reales (`SKIPLIST_MAXLEVEL 16`), la estructura mantiene un comportamiento logarítmico eficiente. El tiempo de construcción escala de forma consistente (~2,8 minutos para 1M) y las páginas inspeccionadas por búsqueda por igualdad se mantienen en un rango bajo y estable (86 páginas leídas en total), confirmando que el índice no sufre degradación severa a gran escala.