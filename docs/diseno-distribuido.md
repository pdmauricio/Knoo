# Diseño distribuido: fragmentación, asignación y replicación

> **Estado: propuesta de diseño completada con resultados experimentales.** Las cifras de carga y distribución corresponden a la ejecución realizada en Docker. Las pruebas de latencia, caída de nodos y concentración de accesos deberán ejecutarse para completar la evaluación.

## 1. Escenario y supuestos

- **Nodos:** tres contenedores PostgreSQL: A, B y C.
- **Latencias:** A–B = 20 ms, A–C = 40 ms, B–C = 25 ms.
- **Interpretación de latencias:** se considerarán valores de ida y vuelta (RTT), medidos mediante `ping`. Se utilizará `tc netem` para introducir retrasos de red controlados. Si se configuran retrasos simétricos de salida, cada extremo deberá introducir la mitad del RTT objetivo.
- **Carga:** aproximadamente 70 % lecturas y 30 % escrituras, con consultas locales y consultas que involucran más de un nodo.
- **Pruebas obligatorias:** caída de un nodo y cambio en la concentración de accesos entre nodos.
- **Alcance:** no se construye un DBMS distribuido; se utilizan las funciones de PostgreSQL (particionado declarativo y `postgres_fdw`).

## 2. Datos

Los datos fueron generados con `scripts/generar_distribuido.py` (semilla 42, utilizando únicamente la biblioteca estándar de Python). Se cargaron en una base de datos independiente llamada `distribuido`, sin modificar la base original `knoo`.

| Relación | Filas | Descripción |
|---|---:|---|
| `courses` | 500 | Cada curso tiene una región (0, 1, 2). |
| `users` | 100 500 | 100 000 estudiantes y 500 docentes, cada uno con región. |
| `teacher_schedules` | 2 500 | 5 horarios por curso, con un docente de la región del curso. |
| `enrollments` | 1 000 000 | Relación principal. 10 cursos distintos por estudiante. `UNIQUE (student_id, course_id)`. |

### 2.1. Resultados de la carga en Docker

La carga se realizó correctamente en el contenedor `knoo_pg`, mediante PostgreSQL y los scripts `schema.sql` y `cargar_y_verificar.sql`.

| Operación | Resultado | Tiempo |
|---|---:|---:|
| Carga de `users` | 100 500 filas | 571.202 ms |
| Carga de `courses` | 500 filas | 2.201 ms |
| Carga de `teacher_schedules` | 2 500 filas | 39.128 ms |
| Carga de `enrollments` | 1 000 000 filas | 19.070 s |
| `ANALYZE` | Ejecutado correctamente | 448.993 ms |

Las cuatro relaciones alcanzaron exactamente la cantidad de registros esperada.

**Nota:** estos resultados corresponden a la ejecución realizada en el contenedor. Se debe comprobar la versión exacta de PostgreSQL mediante `SELECT version();` antes de afirmar que las mediciones corresponden específicamente a PostgreSQL 18.

### 2.2. Propiedades medidas

**Reparto por hash (`student_id % 3`):**

| Nodo | Matrículas |
|---|---:|
| A (0) | 333 330 |
| B (1) | 333 340 |
| C (2) | 333 330 |

**Reparto por región del estudiante:**

| Nodo | Matrículas |
|---|---:|
| A (región 0) | 332 420 |
| B (región 1) | 334 060 |
| C (región 2) | 333 520 |

Otros resultados de las verificaciones:

- Matrículas correspondientes a cursos de una región diferente a la del estudiante: **20,1 %**.
- Registros incoherentes entre docente, horario y curso: **0**.
- Tamaño total de la base de datos: **128 MB**.
- Tamaño de `enrollments`: **100 MB**.

Los resultados muestran que ambas estrategias consiguen una distribución bastante equilibrada de las matrículas. Además, el 20,1 % de matrículas fuera de la región del estudiante permite evaluar consultas que requieren acceder a información relacionada con otras regiones.

### 2.3. Integridad referencial

En la carga inicial se verificó la integridad referencial mediante claves foráneas dentro de una única base de datos.

Sin embargo, al distribuir físicamente las tablas entre distintos nodos, PostgreSQL no puede mantener directamente claves foráneas que referencien tablas remotas mediante `postgres_fdw`.

Por ello, la integridad referencial entre fragmentos deberá garantizarse desde la aplicación o mediante validaciones adicionales al insertar y modificar registros.

Esto implica que una inserción podría ser válida localmente, pero referenciar un estudiante o curso inexistente en otro nodo si no se realizan las verificaciones correspondientes. También aumenta la complejidad de las operaciones de actualización y eliminación.

## 3. Estrategia S1: fragmentación por hash del estudiante

| Elemento | Decisión |
|---|---|
| Fragmentación | `enrollments` y los estudiantes de `users` mediante `student_id % 3` (fragmentación horizontal). |
| Asignación | Fragmento 0 → A, fragmento 1 → B, fragmento 2 → C. |
| Replicación | `courses`, `teacher_schedules` y los registros de los 500 docentes se mantienen en los tres nodos. |
| Idea principal | Conseguir un reparto uniforme de los datos y de la carga, sin depender de la región geográfica del estudiante. |

### Ventajas

- El reparto por hash consigue una distribución prácticamente uniforme: 333 330, 333 340 y 333 330 matrículas por nodo.
- Las consultas relacionadas con un estudiante específico pueden resolverse en un solo nodo, porque sus matrículas y su registro se encuentran en el mismo fragmento.
- Las operaciones de inserción de matrículas se pueden dirigir directamente al nodo correspondiente calculando `student_id % 3`.
- La estrategia no depende de la distribución regional ni de la cantidad de estudiantes que tenga cada región.
- Ante un cambio de concentración de accesos hacia una región específica, los estudiantes de esa región continúan distribuidos entre los tres nodos, reduciendo el riesgo de sobrecargar un único servidor.

### Desventajas

- Las consultas que buscan todas las matrículas de un curso necesitan consultar los tres nodos, ya que los estudiantes de un mismo curso pueden estar repartidos entre ellos.
- Las consultas que agrupan matrículas por curso también requieren combinar los resultados obtenidos en los diferentes nodos.
- Se necesita un mecanismo de enrutamiento que calcule el nodo correspondiente a partir del identificador del estudiante.
- Si se modifica el criterio de fragmentación o la cantidad de nodos, puede ser necesario redistribuir los datos.

### Consultas y localidad

Una consulta como:

`SELECT count(*) FROM enrollments WHERE student_id = X;`

puede ejecutarse localmente, porque todas las matrículas del estudiante se encuentran en un único nodo.

En cambio:

`SELECT * FROM enrollments WHERE course_id = C;`

requiere consultar A, B y C, ya que no existe una correspondencia directa entre el identificador del curso y el nodo que almacena todas sus matrículas.

Para facilitar las consultas distribuidas se utilizará `postgres_fdw`, permitiendo acceder a las tablas remotas y combinar los resultados.

## 4. Estrategia S2: fragmentación por región (localidad)

| Elemento | Decisión |
|---|---|
| Fragmentación | `enrollments` y los estudiantes mediante la región del estudiante (fragmentación horizontal derivada). |
| Asignación | Región 0 → A, región 1 → B, región 2 → C. |
| Replicación | Igual que S1: `courses`, `teacher_schedules` y los 500 docentes se mantienen en los tres nodos. |
| Idea principal | Aprovechar la localidad de los datos para que las operaciones de una región se ejecuten en su nodo correspondiente. |

### Ventajas

- Las consultas relacionadas con estudiantes de una región pueden resolverse en su nodo correspondiente.
- Las operaciones de inserción se dirigen directamente al nodo asignado a la región del estudiante.
- Se favorece la localidad de los datos cuando la mayoría de las consultas involucran estudiantes, cursos y operaciones de una misma región.
- Las relaciones con los cursos de una misma región pueden aprovechar la información local de `courses` y `teacher_schedules`, ya que estas tablas están replicadas.
- El reparto medido también es equilibrado: A almacena 332 420 matrículas, B 334 060 y C 333 520.

### Desventajas

- Si la mayoría de los accesos se concentran en una sola región, el nodo correspondiente recibirá una mayor cantidad de operaciones.
- Una distribución equilibrada de registros no garantiza una distribución equilibrada de las consultas.
- Las consultas que involucran estudiantes de diferentes regiones requieren acceder a varios nodos.
- El 20,1 % de las matrículas corresponde a cursos de una región diferente a la del estudiante, por lo que algunas consultas pueden necesitar información distribuida.
- Si cambia la región de un estudiante, será necesario mover sus datos y sus matrículas al nodo correspondiente.

### Efecto del cambio de concentración

Para evaluar esta estrategia se realizará una prueba donde el 80 % de las operaciones se concentre en una región.

En ese escenario, el nodo que almacena los datos de dicha región recibirá la mayor parte de las solicitudes, mientras que los otros dos tendrán una carga considerablemente menor.

Esto puede generar un cuello de botella y reducir el rendimiento general, aunque la cantidad total de registros esté equilibrada.

En comparación, S1 distribuye los estudiantes de esa misma región entre los tres nodos mediante el hash de su identificador. Por lo tanto, se espera que S1 tenga un comportamiento más uniforme cuando existe una concentración regional de accesos.

## 5. Replicación: qué se replica y por qué

### 5.1. Tablas replicadas

Se replicarán las siguientes tablas en los tres nodos:

- `courses`: 500 registros.
- `teacher_schedules`: 2 500 registros.
- Registros de los 500 docentes de `users`.

Se eligieron porque son tablas relativamente pequeñas, se consultan frecuentemente y se espera que tengan una cantidad reducida de modificaciones.

Al tener copias locales, los nodos pueden resolver muchas consultas sin comunicarse con otros servidores.

Los registros de estudiantes no se replican, porque forman parte de la fragmentación principal y deben permanecer asociados a sus matrículas.

### 5.2. Tablas no replicadas

No se replicarán:

- `enrollments`: 1 000 000 de registros.
- Los 100 000 registros de estudiantes de `users`.

La razón es evitar triplicar el almacenamiento y aumentar innecesariamente el costo de las escrituras.

Cada nodo almacenará únicamente el fragmento que le corresponde.

### 5.3. Propagación de cambios

Se propone utilizar replicación lógica de PostgreSQL.

Un nodo actuará como publicador principal de las tablas replicadas y los otros dos actuarán como suscriptores.

Cuando se modifique un curso o un horario en el nodo principal:

1. Se ejecuta la modificación en el publicador.
2. PostgreSQL registra el cambio en su mecanismo de replicación lógica.
3. Los suscriptores reciben el cambio.
4. Las copias locales de las tablas se actualizan en los otros nodos.

Las escrituras de estas tablas se dirigirán al nodo principal para evitar modificaciones independientes que puedan generar inconsistencias.

La replicación lógica propuesta será asíncrona. Por ello, la modificación local no necesariamente espera a que los otros nodos reciban el cambio. Puede existir un pequeño retraso de propagación relacionado con la red y el procesamiento de cada suscriptor.

Las latencias de 20, 25 y 40 ms representan los costos de comunicación de red definidos para el escenario, pero no deben interpretarse como un retraso fijo garantizado de la replicación.

### 5.4. Disponibilidad ante la caída de un nodo

Si un nodo falla:

- Los fragmentos de `enrollments` almacenados exclusivamente en ese nodo dejarán de estar disponibles.
- Los otros dos nodos podrán continuar trabajando con sus propios fragmentos.
- Las tablas replicadas seguirán disponibles en los nodos que permanezcan activos.
- Las consultas distribuidas que necesiten información del nodo caído podrían fallar o devolver resultados incompletos.

Como variante experimental se evaluará replicar cada fragmento de matrículas en un nodo vecino.

Esto aumentaría la disponibilidad, pero también incrementaría el almacenamiento y el costo de las escrituras, porque cada modificación debería propagarse a la copia correspondiente.

Si se replicara cada fragmento una vez adicional, el almacenamiento de `enrollments` pasaría aproximadamente de 100 MB a 200 MB en total, sin contar índices y sobrecarga adicional. La escritura también tendría un costo adicional de comunicación y mantenimiento de la réplica.

La recuperación automática y el cambio de nodo principal no forman parte del diseño inicial; se evaluarán como una posible mejora.

## 6. Dónde van los índices

### 6.1. B-tree

Se utilizará B-tree para las consultas sobre las tablas principales.

La restricción:

`UNIQUE (student_id, course_id)`

crea un índice que permite buscar matrículas mediante el identificador del estudiante y el curso, además de garantizar que no existan matrículas duplicadas para la misma combinación.

También se evaluará agregar un índice sobre `course_id`, porque las consultas que buscan todas las matrículas de un curso necesitan localizar registros distribuidos entre diferentes nodos.

El B-tree es adecuado para esta situación porque permite búsquedas eficientes y ocupa considerablemente menos espacio que la estimación de la implementación de Skip List utilizada en el proyecto.

### 6.2. Skip List

No se utilizará inicialmente Skip List sobre el millón de matrículas, debido al costo de almacenamiento estimado para nuestra implementación.

Considerando que cada clave requiere aproximadamente una página de 8 KB, una estructura con 100 000 claves necesitaría alrededor de 781 MB, mientras que una con un millón de claves podría superar los 7,8 GB.

Un fragmento de aproximadamente 333 000 claves podría requerir alrededor de 2,6 GB por nodo.

Por este motivo, se propone evaluar Skip List sobre un conjunto reducido de datos de `enrollments`, utilizando diferentes tamaños de prueba, por ejemplo 1 000, 5 000, 10 000 y 50 000 claves.

Se comparará con B-tree considerando:

- Tiempo de inserción.
- Tiempo de búsqueda.
- Tiempo de eliminación.
- Espacio utilizado.
- Comportamiento al aumentar la cantidad de claves.

De esta manera, se podrá evaluar la implementación de Skip List sin que su consumo de memoria afecte el funcionamiento de los contenedores.

## 7. Consultas de prueba

| Tipo | Consulta | S1: Hash | S2: Región |
|---|---|---|---|
| Local | `SELECT count(*) FROM enrollments WHERE student_id = X` | Un nodo, calculando `student_id % 3`. | Un nodo, identificando la región del estudiante. |
| Multi-nodo | `SELECT course_id, count(*) FROM enrollments GROUP BY course_id` | Consulta los tres nodos y combina los resultados. | Consulta los tres nodos y combina los resultados. |
| Multi-nodo | `SELECT * FROM enrollments WHERE course_id = C` | Consulta los tres nodos porque las matrículas del curso están distribuidas por estudiante. | Consulta los tres nodos porque los estudiantes pueden pertenecer a diferentes regiones. |
| Escritura | `INSERT INTO enrollments ...` | Se dirige al nodo calculado mediante `student_id % 3`. | Se dirige al nodo correspondiente a la región del estudiante. |
| Escritura replicada | Modificar un horario en `teacher_schedules`. | Se ejecuta en el publicador y se propaga a los otros nodos. | Se ejecuta en el publicador y se propaga a los otros nodos. |

Las consultas multi-nodo utilizarán `postgres_fdw` para acceder a los fragmentos remotos.

Se medirán los tiempos de ejecución con y sin latencia de red para identificar cuánto influye la comunicación entre nodos.

## 8. Experimentos previstos (I-8)

### Experimento 1: carga 70/30

Se ejecutará un generador de operaciones que simule una carga de aproximadamente 70 % de lecturas y 30 % de escrituras.

Se documentarán:

- Semilla utilizada.
- Cantidad total de operaciones.
- Distribución de claves.
- Porcentaje de lecturas y escrituras.
- Tiempos de respuesta.

Se realizarán las pruebas con S1 y S2 para comparar su rendimiento.

### Experimento 2: consultas locales y multi-nodo

Se compararán consultas que requieren acceder a un único nodo con consultas que necesitan consultar varios nodos.

Se evaluará el efecto de las latencias configuradas mediante `tc netem` y el costo de combinar los resultados.

### Experimento 3: caída de un nodo

Se detendrá uno de los contenedores mediante:

`docker stop knoo_pg`

Se observará qué consultas dejan de funcionar, cuáles siguen disponibles y qué sucede con las tablas replicadas.

También se evaluará la recuperación al volver a iniciar el contenedor.

### Experimento 4: cambio de concentración de accesos

Se modificará la distribución de operaciones para concentrar el 80 % de los accesos en una sola región.

Se compararán ambas estrategias:

- S1: se espera una distribución más uniforme de solicitudes gracias al hash.
- S2: se espera una mayor concentración de solicitudes en el nodo de la región seleccionada.

Se medirán los tiempos de respuesta y la carga de cada nodo.

### Experimento 5: comparación B-tree y Skip List

Se evaluarán ambos índices utilizando conjuntos de datos de diferentes tamaños.

Se compararán los tiempos de búsqueda, inserción y eliminación, además del espacio utilizado.

El objetivo es determinar en qué situaciones resulta conveniente cada estructura.

## 9. Decisiones de diseño y justificación

| Decisión | Elección | Justificación |
|---|---|---|
| Fragmentación S1 | Hash por `student_id % 3` | Permite distribuir uniformemente las matrículas y evitar depender de la región. |
| Fragmentación S2 | Por región del estudiante | Favorece la localidad de las consultas regionales. |
| Asignación | Un fragmento principal por nodo | Facilita la administración y el enrutamiento de operaciones. |
| Replicación | `courses`, `teacher_schedules` y docentes | Son datos pequeños y consultados frecuentemente. |
| Propagación | Replicación lógica asíncrona | Permite mantener copias de las tablas pequeñas sin realizar manualmente cada modificación. |
| Índices | B-tree en las tablas principales y Skip List en un conjunto reducido | Se prioriza el consumo razonable de almacenamiento y la comparación experimental. |
| Latencias | Valores definidos como RTT | Permite comparar los costos de comunicación mediante mediciones de `ping`. |

### Decisiones pendientes de validación

- [ ] Confirmar la versión exacta de PostgreSQL mediante `SELECT version();`.
- [ ] Medir las latencias A–B, A–C y B–C mediante `ping`.
- [ ] Configurar y verificar los retrasos mediante `tc netem`.
- [ ] Implementar y probar la replicación lógica.
- [ ] Ejecutar las pruebas de caída de un nodo.
- [ ] Ejecutar las pruebas de concentración del 80 % de accesos en una región.
- [ ] Comparar experimentalmente B-tree y Skip List.
- [ ] Evaluar la variante de replicación de fragmentos en nodos vecinos.

---

**Conclusión del diseño**

Los resultados iniciales muestran que las dos estrategias consiguen distribuir de manera equilibrada el millón de matrículas entre los tres nodos.

S1 presenta una ventaja cuando se busca repartir uniformemente la carga sin depender de la región de los estudiantes. S2 ofrece una ventaja cuando las consultas se concentran en una región específica y se busca aprovechar la localidad de los datos.

Sin embargo, la distribución equilibrada de registros no garantiza por sí sola un rendimiento equilibrado. Por eso, será necesario comparar ambas estrategias mediante las pruebas de carga, latencia, concentración de accesos y caída de nodos.

La elección final dependerá de los resultados de estos experimentos y del comportamiento observado en las consultas locales y distribuidas.