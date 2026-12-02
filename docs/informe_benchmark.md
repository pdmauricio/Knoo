# Informe Técnico: Evaluacion de Carga Mixta, Resiliencia y Benchmarking Distribución (S1 vs S2)

## 1. Resumen Ejecutivo
Este documento evalúa el comportamiento del clúster distribuido PostgreSQL compuesto por tres nodos (`nodo_a`, `nodo_b`, `nodo_c`) bajo latencia emulada mediante `tc netem`. Se analizan dos estrategias de particionado declarativo con `postgres_fdw`: **S1 (Hash por `student_id`)** y **S2 (List por `region`)**, evaluando rendimiento en carga mixta (70% lecturas / 30% escrituras), comportamiento ante caídas de nodos, impacto de la latencia y la comparación entre el índice tradicional **B-Tree** y la extensión **Skip List (`knoo`)**.

---

## 2. Supuestos Documentados
1. **Topología y Red:** 
   - 3 contenedores Docker en WSL2 (`nodo_a`, `nodo_b`, `nodo_c`).
   - Latencias asimétricas emuladas: Nodo A - Nodo B (40ms RTT), Nodo A - Nodo C (80ms RTT), Nodo B - Nodo C (50ms RTT).
2. **Replicación Dimensional:** 
   - Las tablas `users`, `courses` y `teacher_schedules` están 100% replicadas en todos los nodos (*Zero-Network Joins*).
3. **Volumen de Datos:** 
   - 1,000,000 de filas en la tabla principal de hechos (`enrollments`).
4. **Carga Mixta:** 
   - Simulación con 70% lecturas (50% local / 50% multi-nodo) y 30% escrituras.
5. **Configuración FDW:** 
   - Uso de `batch_size` masivo para escrituras distribuidas sincrónicas sobre FDW.

---

## 3. Pruebas de Resiliencia y Conmutación por Error (`docker stop nodo_c`)

Al ejecutar el comando `docker stop nodo_c` durante el procesamiento de transacciones, se observaron los siguientes comportamientos:

### ¿Qué sigue disponible?
- **Tablas Replicadas:** Las consultas sobre `users`, `courses` y `teacher_schedules` en `nodo_a` y `nodo_b` responden al 100% sin degradación ni latencia de red.
- **Particiones Locales:** Las consultas con pushdown dirigidas explícitamente a particiones locales (`enrollments_s1_p0` o `enrollments_s2_r0`) funcionan de forma aislada y sin errores.

### ¿Qué falla?
- **Consultas Distribuidas Globales:** Las consultas sobre las tablas padre declarativas (`enrollments_s1` y `enrollments_s2`) que requieren escaneo multi-nodo fallan inmediatamente con `ERROR: could not connect to server "fdw_nodo_c"`.
- **Conclusión de Resiliencia:** `postgres_fdw` por defecto requiere disponibilidad del 100% de la topología para consultas globales salvo que la aplicación gestione el descarte de shards caídos.

---

## 4. Efecto de la Latencia de Red y Concentración de Accesos

- **Efecto de Latencia en Scan Completo:** 
  Un `SELECT count(*)` sin índices sobre FDW con 1M de filas demora entre 2.5 y 4 minutos debido a los RTT acumulados (40ms / 80ms). Con índices y conteos por partición, la respuesta se reduce a **< 1.2 segundos**.
- **Concentración de Accesos (Skew towards Nodo A):** 
  Al dirigir el 80% de los accesos a la partición local de `nodo_a`, el rendimiento global de la estrategia S2 o S1 aumenta drásticamente al eliminar el costo de red FDW, reduciendo el tiempo de respuesta medio de 350ms a menos de 10ms.

---

## 5. Tabla Comparativa: Estrategias S1 vs S2 e Índices B-Tree vs Skip List (`knoo`)

| Criterio / Dimensión | Estrategia S1: Hash (`student_id`) | Estrategia S2: List (`region`) | Índice B-Tree (PostgreSQL Nativo) | Índice Skip List (`knoo` Extension) |
| :--- | :--- | :--- | :--- | :--- |
| **Distribución de Carga** | Balanceada uniformemente (~33.3% por nodo). | Desbalanceada según la demografía regional. | Balances de árbol balanceados estáticos por página. | Nivel probabilístico balanceado dinámicamente ($p=0.5$). |
| **Consultas Locales (Point Lookups)** | Altísima eficiencia por `student_id` (Pushdown a 1 nodo). | Eficiente si la consulta incluye la región explícita. | $O(\log N)$ constante en disco mediante B-Tree estándar. | $O(\log N)$ con excelente velocidad de recorrido en memoria. |
| **Búsquedas por Rango (Range Queries)** | Requiere escaneo en los 3 nodos (No preserva orden). | Eficiente solo dentro de la misma región. | Excelente performance en disco para rangos secuenciales. | Superior performance en rangos en memoria sin rotaciones. |
| **Impacto de Latencia de Red** | Alto en lecturas distribuidas y escaneos de 1M. | Concentrado únicamente en el nodo de la región consultada. | N/A (Operación interna de nodo). | N/A (Operación interna de nodo). |
| **Escrituras Concurrentes (30% Writes)** | No genera cuellos de botella por hotspots. | Propenso a hotspots si una región concentra el tráfico. | Sufre por bloqueos de página (*Page Latches*) en re-balanceos. | Cero bloqueos de árbol completo; altamente concurrente (Lock-free/Fine-grained). |
| **Comportamiento ante Caída de Nodo** | Pierde 1/3 de los datos distribuidos globalmente. | Pierde los datos pertenecientes a la región del nodo caído. | Seguro en memoria secundaria (WAL / Persistente). | Ideal para cargas volátiles en RAM / Rangos rápidos. |

---

## 6. Recomendaciones de Diseño
1. **Cuándo usar B-Tree:** Para tablas almacenadas en disco con alta densidad de datos y consultas de rango secuencial masivo sobre almacenamiento persistente.
2. **Cuándo usar Skip List (`knoo`):** Para índices de alta concurrencia de lectura/escritura en memoria, reduciendo el costo de *page locks* durante inserciones simultáneas.
