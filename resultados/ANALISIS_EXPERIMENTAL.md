# Informe de Análisis Experimental de Índices (Dataset D2)

## 1. Entorno de Experimentos y Metodología
- **Motor de BD:** PostgreSQL 18 (Docker en WSL2).
- **Entorno de Ejecución:** Evaluación unificada en la misma máquina host para garantizar la validez comparativa entre las 3 variantes (`sinindice`, `btree`, `skiplist`).
- **Diseño Experimental:** Matriz de 3 volúmenes ($100k, 500k, 1M$) $\times$ 3 variantes $\times$ 5 repeticiones (45 corridas en total).
- **Métrica Representativa:** Se utilizó la **mediana** de las 5 repeticiones por cada variante y volumen para mitigar el impacto de ruido de red local o picos de CPU del sistema operativo host.

---

## 2. Definición y Justificación de Cargas

### Carga Favorable para B-Tree y SkipList (W1: Point Lookups / W2 y W4: Range Queries)
- **Definición:** 
  - **W1:** Consultas puntuales por igualdad (`WHERE valor = X`).
  - **W2 / W4:** Consultas por rango corto (`BETWEEN X AND X+50`) y rango extendido (`BETWEEN X AND X+500`).
- **Justificación:** Los índices B-Tree y SkipList reducen la complejidad de búsqueda de $O(N)$ (Sequential Scan) a $O(\log N)$. Mientras que en la variante `sinindice` el tiempo de respuesta crece de forma estrictamente lineal conforme aumenta el volumen de datos (100k a 1M), en las estructuras indexadas el costo se mantiene acotado con incrementos logarítmicos prácticamente imperceptibles.

### Carga Neutra / Desfavorable (W3: Inserción Masiva)
- **Definición:** Operaciones de modificación e inserción continua (`INSERT INTO ...`).
- **Justificación:** Mantener las estructuras de índice introduce un *overhead* inevitable durante las operaciones de escritura. B-Tree requiere realizar balanceos y particiones de nodos ($O(\log N)$ adicionales), mientras que SkipList debe calcular niveles probabilísticos y reestructurar punteros hacia adelante (*forward pointers*). La variante `sinindice` representa el límite inferior en tiempo de inserción al escribir directamente sobre las páginas del Heap de PostgreSQL sin sobrecarga de mantenimiento.

---

## 3. Análisis Comparativo de Resultados

### A. Tiempo de Construcción del Índice
- **B-Tree:** Muestra tiempos de construcción optimizados gracias al algoritmo de *bulk-loading* (ordenamiento previo y llenado en bloque por páginas), lo que reduce la cantidad de operaciones I/O durante la creación inicial.
- **SkipList:** Presenta un tiempo de creación mayor que escala progresivamente hacia 1M de registros debido a la asignación probabilística de niveles nodo por nodo y a la gestión dinámica de punteros.

### B. Tamaño de Almacenamiento (Footprint)
- **B-Tree:** Ofrece mayor densidad de empaquetamiento y aprovechamiento del tamaño de página (8 KB por defecto en PostgreSQL), resultando en un menor consumo de disco/memoria.
- **SkipList:** Requiere un *footprint* de almacenamiento superior respecto a B-Tree debido a la sobrecarga (*overhead*) de mantener múltiples punteros por nodo de acuerdo a la altura aleatoria asignada en su estructura.

### C. Desempeño en Consultas (W1, W2, W4)
- **Point Lookups (W1):** B-Tree y SkipList superan por varios órdenes de magnitud a `sinindice`. SkipList demuestra un rendimiento logarítmico sumamente competitivo frente a B-Tree en lecturas puntuales.
- **Range Queries (W2, W4):** B-Tree obtiene una ligera ventaja en escaneos por rango continuo gracias al enlace secuencial en su nivel de hojas (*leaf nodes*). SkipList mantiene un comportamiento estable, superando ampliamente el escaneo secuencial de `sinindice`.

---

## 4. Estructura de Entregables en `resultados/`
- `experimentos.csv`: Matriz con los datos crudos de las 45 ejecuciones.
- `medianas_experimentos.csv`: Resumen consolidado con las medianas procesadas por volumen y variante.
- `grafico_construccion.png`: Curva de escalabilidad del tiempo de creación del índice.
- `grafico_tamano.png`: Comparativa de tamaño en disco/memoria (MB).
- `grafico_busqueda_w1.png`: Tiempos de búsqueda puntual en escala logarítmica.
- `grafico_insercion_w3.png`: Impacto en el tiempo de inserción.