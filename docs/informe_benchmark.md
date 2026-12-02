# Informe técnico: carga mixta, resiliencia y comparación de estrategias de distribución (S1 vs S2) e índices (B-tree vs Skip List)

## 1. Resumen

Este documento resume el comportamiento del clúster de tres nodos PostgreSQL (`nodo_a`, `nodo_b`, `nodo_c`) con latencia emulada mediante `tc netem`, y compara dos estrategias de particionado declarativo con `postgres_fdw`: **S1** (hash por `student_id`) y **S2** (lista por `region`). También compara el B-tree nativo con la Skip List (`skiplist`) implementada por el equipo.

**Estado de la evidencia.** Los resultados de índices (sección 5) provienen de `resultados/experimentos.csv` (5 repeticiones por caso) y son reproducibles. Las observaciones de las secciones 3 y 4 fueron reportadas por el equipo a partir de ejecuciones manuales; **no hay registro crudo en el repositorio** y no se repitieron 5 veces, por lo que deben leerse como observaciones y no como mediciones. Están marcadas con **[Observación]**.

---

## 2. Supuestos documentados

1. **Topología y red.**
   - 3 contenedores Docker en WSL2 (`nodo_a` 172.28.0.2, `nodo_b` 172.28.0.3, `nodo_c` 172.28.0.4).
   - `scripts/aplicar_latencias.sh` aplica con `tc netem` un retardo de salida de 20 ms (A↔B), 40 ms (A↔C) y 25 ms (B↔C) en cada sentido. El ida y vuelta esperado es por tanto de unos 40, 80 y 50 ms. **[VERIFICAR con `ping` y, si la consigna entiende 20/40/25 ms como RTT, reducir los retardos a la mitad.]**
2. **Replicación.**
   - Según el diseño (`docs/diseno-distribuido.md`), se replican en los tres nodos `courses`, `teacher_schedules` y los 500 docentes de `users`; los 100 000 estudiantes y `enrollments` no se replican. **[VERIFICAR que el entorno ejecutado coincide con este diseño: la versión anterior de este informe decía que `users` completa estaba replicada.]**
   - La replicación lógica entre nodos está propuesta pero no hay script que la configure en el repositorio.
3. **Volumen.** 1 000 000 de filas en la relación principal `enrollments` (datos de `scripts/generar_distribuido.py`, semilla 42).
4. **Carga mixta.** `scripts/benchmark_carga_mixta.py`: 70 % lecturas (mitad locales por `student_id`, mitad agregados sobre un rango de estudiantes) y 30 % escrituras, 10 hilos de 100 operaciones, con un modo de sesgo hacia el nodo A. En S2 las escrituras usan siempre `region = 0`, lo que sesga la comparación S1 contra S2.
5. **FDW.** `postgres_fdw` con particiones remotas como tablas foráneas; las escrituras remotas son síncronas.

---

## 3. Pruebas de resiliencia (`docker stop nodo_c`) — [Observación]

### Qué sigue disponible

- **Tablas replicadas** (`courses`, `teacher_schedules`): las consultas en `nodo_a` y `nodo_b` responden sin tocar la red.
- **Particiones locales:** las consultas dirigidas explícitamente a una partición local (`enrollments_s1_p0` o `enrollments_s2_r0`) funcionan de forma aislada.

### Qué falla

- **Consultas globales** sobre las tablas padre `enrollments_s1` y `enrollments_s2`, que escanean las tres particiones, fallan de inmediato con `ERROR: could not connect to server "fdw_nodo_c"`.
- **Conclusión:** `postgres_fdw` exige que todos los nodos estén disponibles para consultas globales, salvo que la aplicación evite el nodo caído. Sin réplica de `enrollments`, se pierde el acceso a un tercio de los datos.

---

## 4. Efecto de la latencia y de la concentración de accesos — [Observación]

- **Escaneo completo.** Un `SELECT count(*)` sin índices sobre `postgres_fdw` con 1 000 000 de filas tardó entre 2,5 y 4 minutos con la latencia activa. Con índices y conteos por partición, menos de 1,2 s.
- **Concentración de accesos.** Al dirigir el 80 % de los accesos a la partición local de `nodo_a`, el tiempo medio por operación bajó de unos 350 ms a menos de 10 ms, porque desaparece el costo de red hacia B y C. Esto no es una ventaja de la estrategia: muestra que lo que domina es cuántas operaciones cruzan la red, y que una concentración en un nodo lo vuelve el cuello de botella en términos de carga.

**Pendiente para validar esta sección:** repetir cada prueba al menos 5 veces, guardar los logs en `resultados/` y comparar S1 y S2 con la misma carga (corrigiendo la región fija en las escrituras de S2).

---

## 5. Índices: B-tree vs Skip List (medido)

Datos D2 (enteros aleatorios únicos), PostgreSQL 18.6, `shared_buffers=128MB`, mediana de 5 repeticiones (`resultados/medianas_experimentos.csv`). Las consultas son las del runner `scripts/benchmark-runner.py`: 1 000 búsquedas por igualdad, 1 000 rangos de ancho 50, 500 rangos de ancho 500 y una inserción de 1 000 filas.

| Filas | Variante | Construcción (s) | Índice (MiB) | 1 000 búsquedas (ms) | 1 000 rangos ancho 50 (ms) | 500 rangos ancho 500 (ms) | 1 000 inserciones (ms) |
|---|---|---:|---:|---:|---:|---:|---:|
| 100 000 | Sin índice | – | – | 3 642,8 | 4 219,5 | 2 099,7 | 4,89 |
| 100 000 | B-tree | 0,052 | 2,2 | 3,98 | 20,5 | 16,4 | 5,26 |
| 100 000 | Skip List | 3,90 | 781,2 | 38,2 | 81,2 | 120,9 | 22,2 |
| 500 000 | Sin índice | – | – | 13 886,6 | 14 719,6 | 7 533,2 | 5,03 |
| 500 000 | B-tree | 0,170 | 10,7 | 4,05 | 24,4 | 18,5 | 5,43 |
| 500 000 | Skip List | 31,9 | 3 906,3 | 44,5 | 99,8 | 143,6 | 22,4 |
| 1 000 000 | Sin índice | – | – | 18 369,6 | 19 946,9 | 9 961,5 | 7,02 |
| 1 000 000 | B-tree | 0,371 | 21,5 | 4,45 | 29,3 | 21,4 | 5,94 |
| 1 000 000 | Skip List | 98,1 | 7 812,5 | 297,7 | 1 332,7 | 703,1 | 16,9 |

### Lectura de los resultados

- **Frente a no tener índice**, la Skip List acelera las búsquedas por igualdad entre 60 y 310 veces. El B-tree lo hace entre 900 y 4 000 veces.
- **Frente al B-tree**, con 1 000 000 de filas la Skip List es 67 veces más lenta en búsquedas, entre 33 y 45 veces más lenta en rangos, 265 veces más lenta en construirse y 364 veces más grande.
- **Causa principal:** la implementación usa una página de 8 KB por clave, de modo que cada salto de la lista es una lectura de página y el índice crece a 7,6 GiB con 1 000 000 de claves. El B-tree guarda cientos de claves por página.
- **Salto entre 500 000 y 1 000 000:** la Skip List pasa de 44,5 a 297,7 ms. Sospechamos que el índice de 7,6 GiB deja de caber en caché frente a `shared_buffers=128MB`; no se midió.
- **Inserción:** la carga del runner inserta 1 000 copias de una misma clave menor que todas las existentes, así que no representa inserciones aleatorias y no permite concluir cómo escala la inserción.

### Comparación de estrategias de distribución (diseño)

| Criterio | S1: hash (`student_id % 3`) | S2: lista (`region`) |
|---|---|---|
| Reparto de las 1 000 000 de matrículas (medido) | 333 330 / 333 340 / 333 330 | 332 420 / 334 060 / 333 520 |
| Consulta por estudiante | Un nodo (por `student_id % 3`) | Un nodo si se conoce la región |
| Consulta por curso | Los tres nodos | Los tres nodos (20,1 % de las matrículas son de otra región) |
| Concentración de accesos en una región | Se reparte entre los nodos | Satura el nodo de esa región |
| Caída de un nodo | Se pierde 1/3 de los estudiantes y sus matrículas, repartidos sin relación con la región | Se pierde la región del nodo caído |
| Escrituras | Se enrutan por hash desde la aplicación | Se enrutan por región |

Esta tabla describe el diseño y el reparto medido; la comparación de rendimiento entre S1 y S2 con carga 70/30 está pendiente de medición.

---

## 6. Recomendaciones

1. **Usar B-tree** en los fragmentos de `enrollments` (por ejemplo `UNIQUE (student_id, course_id)` e índice sobre `course_id`): es el más rápido en lecturas, rangos, construcción y espacio en todas las pruebas.
2. **La Skip List (versión actual) no se recomienda** para el millón de matrículas: un fragmento de unas 333 000 claves ocuparía del orden de 2,6 GB por nodo. Solo mejora al acceso sin índice, nunca al B-tree.
3. **Mejora futura de la Skip List:** guardar varias claves por página y enlazar páginas, para acercar su costo de E/S al del B-tree.
4. **Limitaciones de la implementación:** sin eliminación en el índice, sin WAL propio y sin control de concurrencia; la Skip List no es resistente a caídas ni apta para escrituras concurrentes.
5. **Distribución:** la elección entre S1 y S2 depende de dónde se concentren los accesos. Antes de decidir, medir ambas con la misma carga 70/30, 5 repeticiones y las latencias verificadas con `ping`.
