# Skip List como método de acceso de PostgreSQL + distribución de datos

**CS272 – Bases de Datos II · 2026-II · Proyecto «Indexación y Distribución de Datos en PostgreSQL»**

Implementamos una **Skip List** como método de acceso (índice) de **PostgreSQL 18.6**, escrita en C y registrada con `CREATE ACCESS METHOD`. Se usa con `CREATE INDEX ... USING skiplist (columna)`. La comparamos con el acceso sin índice y con el B-tree nativo, y diseñamos un escenario distribuido de tres nodos con fragmentación, asignación y replicación.

El informe final (metodología, resultados y análisis) se entrega junto con este repositorio.

> Este repositorio también contiene **Knoo**, la aplicación web de tutorías (React + Express) de la que sale el esquema de datos. La aplicación no es parte de la evaluación del índice; se describe al final.

## Integrantes

Mauricio · Leonardo · Anibal · Ariana · Esteban

## Resumen de resultados

Medianas de 5 repeticiones sobre datos D2 (enteros aleatorios únicos), PostgreSQL 18.6 en Docker. «1 000 búsquedas» son igualdades `WHERE valor = x`.

| Filas | Variante | Construcción | Tamaño del índice | 1 000 búsquedas |
|---|---|---|---|---|
| 100 000 | Sin índice | – | – | 3 642,8 ms |
| 100 000 | B-tree | 0,05 s | 2,2 MiB | 3,98 ms |
| 100 000 | Skip List | 3,9 s | 781 MiB | 38,2 ms |
| 1 000 000 | Sin índice | – | – | 18 369,6 ms |
| 1 000 000 | B-tree | 0,37 s | 21,5 MiB | 4,45 ms |
| 1 000 000 | Skip List | 98,1 s | 7 812 MiB | 297,7 ms |

La Skip List es mucho más rápida que no tener índice, pero más lenta y mucho más grande que el B-tree, porque nuestro diseño usa **una página de 8 KB por clave**. Tabla completa, rangos, inserciones y análisis en el informe y en `resultados/ANALISIS_EXPERIMENTAL.md`.

## Estructura del repositorio

```
.
├── Dockerfile.pg                 # postgres:18 + compilación e instalación de la extensión (PGXS)
├── docker-compose.yml            # Base única (knoo_pg) + Adminer
├── docker-compose.distributed.yml# Tres nodos PostgreSQL (nodo_a, nodo_b, nodo_c) con NET_ADMIN para tc
├── extension/                    # El método de acceso (código propio en C)
│   ├── skiplist.c / skiplist.h   # build, insert, scan, costo, skiplist_dump
│   ├── skiplist--1.0.sql         # CREATE ACCESS METHOD + clase de operadores int4
│   ├── skiplist.control, makefile
│   ├── test_aminsert.sql         # Prueba de construcción e inserción
│   ├── test_rangos.sql           # 400 casos de rango contra recorrido secuencial
│   └── disenho.md, disenho2.md   # Explicación del diseño
├── skiplistPrueba/               # Skip List en memoria, independiente de PostgreSQL
├── db/
│   ├── schema.sql, seed.sql      # Tablas de Knoo
│   ├── init_skiplist.sql         # Carga la extensión y crea bench_items (10 000 filas)
│   ├── benchmark.sql             # Primera comparación (10 000 filas)
│   └── distribuido/              # Esquema, FDW, carga y validación del escenario distribuido
├── scripts/
│   ├── generate_datasets.py      # D1, D2, D3 (semilla 42)
│   ├── generar_workloads.py      # W1–W4 y consultas Zipf (semillas en workloads/SEEDS.md)
│   ├── cargar_d2.sql             # Carga D2 en d2_100k, d2_500k, d2_1m
│   ├── benchmark-runner.py       # Matriz 3 tamaños × 3 variantes × 5 repeticiones
│   ├── analizar_resultados.py    # Medianas y gráficos
│   ├── escalabilidad.sql         # Construcción/búsqueda/rango de una sola corrida
│   ├── generar_distribuido.py    # Datos del escenario distribuido (1 000 000 de matrículas)
│   ├── aplicar_latencias.sh      # tc netem entre nodos
│   └── benchmark_carga_mixta.py  # Carga 70 % lecturas / 30 % escrituras
├── resultados/                   # CSV, gráficos y salidas crudas de los experimentos
├── docs/                         # Diseño distribuido y notas de benchmark
├── knooback/                     # Backend de Knoo (Express + pg)
└── knoo/                         # Frontend de Knoo (React + Vite)
```

## Requisitos

- Docker (en Windows, Docker Desktop con WSL2) y Docker Compose.
- Git.
- Python 3 con `numpy` (datasets y workloads). Para el benchmark y los gráficos: `psycopg2-binary`, `pandas` y `matplotlib`.
- Node.js LTS, solo para la aplicación web.

```bash
pip3 install numpy psycopg2-binary pandas matplotlib
```

## 1. Construir y levantar la base

```bash
git clone https://github.com/pdmauricio/Knoo.git
cd Knoo
docker compose up -d --build
```

La primera vez tarda varios minutos porque compila la extensión dentro de la imagen. Al crearse el volumen, PostgreSQL ejecuta `schema.sql`, `seed.sql` e `init_skiplist.sql`. Verificar versión y extensión:

```bash
docker exec -it knoo_pg psql -U knoo_user -d knoo -c "SELECT version();" -c "SELECT amname FROM pg_am WHERE amname = 'skiplist';"
```

Credenciales locales (definidas en `docker-compose.yml`): base `knoo`, usuario `knoo_user`, contraseña `change_me_local_only`, puerto `5432`. Adminer en http://localhost:8081 (servidor `db`).

**Reiniciar desde cero:** los scripts de inicio solo corren al crear el volumen. Tras cambiar `db/*.sql` o `extension/`, ejecutar `docker compose down -v && docker compose up -d --build`.

## 2. Demostración del índice

```bash
docker exec -it knoo_pg psql -U knoo_user -d knoo
```

```sql
-- PostgreSQL reconoce el método de acceso
SELECT oid, amname, amtype FROM pg_am WHERE amname = 'skiplist';
\dAc skiplist

-- Construcción, inserción y estructura interna
DROP TABLE IF EXISTS demo;
CREATE TABLE demo (id serial, valor int);
INSERT INTO demo (valor) VALUES (50), (20), (80), (10), (65), (30);
CREATE INDEX idx_demo ON demo USING skiplist (valor);
SELECT skiplist_dump('idx_demo');          -- nivel por nivel, con números de bloque
INSERT INTO demo (valor) VALUES (45);
SELECT skiplist_dump('idx_demo');

-- Búsqueda por igualdad y por rango usando el índice
SET enable_seqscan = off;                  -- con tan pocas filas el planificador prefiere recorrer la tabla
EXPLAIN SELECT * FROM demo WHERE valor = 65;                 -- Index Scan using idx_demo
SELECT * FROM demo WHERE valor = 65;                         -- 1 fila
SELECT * FROM demo WHERE valor = 999;                        -- 0 filas
SELECT * FROM demo WHERE valor BETWEEN 20 AND 50 ORDER BY valor;
RESET enable_seqscan;
```

Pruebas automáticas incluidas:

```bash
docker cp extension/test_aminsert.sql knoo_pg:/tmp/ && docker exec -i knoo_pg psql -U knoo_user -d knoo -f /tmp/test_aminsert.sql
docker cp extension/test_rangos.sql  knoo_pg:/tmp/ && docker exec -i knoo_pg psql -U knoo_user -d knoo -f /tmp/test_rangos.sql
```

`test_rangos.sql` compara el índice con un recorrido secuencial; la salida esperada termina con `Casos: 400, fallos: 0` (guardada en `resultados/test_rangos.txt`).

## 3. Cómo funciona (flujo desde PostgreSQL hacia la estructura)

- **Cada página de 8 KB es un nodo** de la Skip List. Los punteros se reemplazan por números de bloque; `InvalidBlockNumber` hace de `NULL`. El bloque 0 es la cabecera.
- Los metadatos (`max_level` y `forward[16]`) están en el *special space* de la página; la clave `int4` y el TID de la fila están en el cuerpo, como tupla de índice (`extension/skiplist.h`).
- `CREATE EXTENSION skiplist` ejecuta `skiplist--1.0.sql`: declara `skiplisthandler`, `CREATE ACCESS METHOD` y la clase de operadores (`<`, `<=`, `=`, `>=`, `>` con `btint4cmp`).
- `skiplisthandler` devuelve la tabla de callbacks (`IndexAmRoutine`).
- `CREATE INDEX` → `skiplistbuild` → `table_index_build_scan` → `skiplist_insert_tuple` por cada fila. Un `INSERT` posterior → `skiplistinsert` → la misma función.
- Consulta → `skiplistcostestimate` (el planificador decide) → `skiplistrescan` (condiciones a límites inferior y superior) → `skiplistgettuple` (primer nodo ≥ límite inferior con `skiplist_first_ge`, luego recorre el nivel 0 hasta pasar el límite superior).
- Altura de cada nodo: `rand()` con probabilidad 0,5, tope 16 (`SKIPLIST_MAXLEVEL`).

Explicación detallada en [`extension/disenho.md`](extension/disenho.md) y [`extension/disenho2.md`](extension/disenho2.md).

## 4. Datasets y workloads reproducibles

```bash
python3 scripts/generate_datasets.py     # D1, D2, D3 en scripts/datasets/ (semilla 42, Zipf alpha = 1,5)
python3 scripts/generar_workloads.py     # W1–W4 y consultas Zipf en scripts/workloads/
```

| Dato | Tamaños | Descripción |
|---|---|---|
| D1 | 100 000 · 500 000 · 1 000 000 | Enteros secuenciales 1..N |
| D2 | ídem | N enteros únicos al azar de 1..4N, semilla 42 |
| D3 | ídem | Datos D2; consultas con distribución Zipf (alpha = 1,5) |

Las semillas de cada workload están en [`scripts/workloads/SEEDS.md`](scripts/workloads/SEEDS.md).

## 5. Reproducir el benchmark (sin índice / B-tree / Skip List)

**a) Cargar D2 en la base** (las tablas `d2_100k`, `d2_500k`, `d2_1m`):

```bash
docker cp scripts/datasets knoo_pg:/tmp/datasets
sed 's#/home/leo/Knoo/scripts/datasets#/tmp/datasets#g' scripts/cargar_d2.sql | docker exec -i knoo_pg psql -U knoo_user -d knoo
```

(`cargar_d2.sql` trae una ruta de la máquina de un integrante; el `sed` la ajusta a la del contenedor.)

**b) Ajustar la conexión.** En `scripts/benchmark-runner.py`, el diccionario `DB_CONFIG` debe coincidir con el compose:

```python
DB_CONFIG = {"dbname": "knoo", "user": "knoo_user", "password": "change_me_local_only",
             "host": "127.0.0.1", "port": "5432"}
```

**c) Ejecutar y analizar:**

```bash
python3 scripts/benchmark-runner.py      # 45 corridas → resultados/experimentos.csv
python3 scripts/analizar_resultados.py   # medianas + gráficos en resultados/
```

Cada fila del CSV registra versión de PostgreSQL, configuración (`shared_buffers`, `work_mem`), tabla, variante, repetición y métricas. La ejecución completa tarda del orden de 30 a 40 minutos (estimado a partir de los tiempos del CSV), sobre todo por la construcción de la Skip List, que se repite 5 veces por tamaño.

**Qué mide el runner** (por repetición): tiempo de `CREATE INDEX` y tamaño del índice; 1 000 búsquedas por igualdad; 1 000 rangos de ancho 50; 500 rangos de ancho 500; y una inserción de 1 000 filas. Las tres variantes ejecutan las mismas consultas sobre la misma tabla. Se reporta la **mediana** de 5 repeticiones.

**Escalabilidad de una sola corrida** (construcción, tamaño, páginas leídas por búsqueda y por rango):

```bash
docker exec -i knoo_pg psql -U knoo_user -d knoo -v N=100000 < scripts/escalabilidad.sql
```

Resultados previos en `resultados/escalabilidad/`.

## 6. Escenario distribuido (tres nodos)

Tres contenedores PostgreSQL en la red `172.28.0.0/16`: `nodo_a` (.2), `nodo_b` (.3) y `nodo_c` (.4), base `distribuido`, usuario `admin`.

```bash
docker compose -f docker-compose.distributed.yml up -d --build
bash scripts/aplicar_latencias.sh        # tc netem; ejecutar desde una terminal interactiva (usa docker exec -it)
docker exec nodo_a ping -c 3 172.28.0.3  # comprobar el retardo efectivo
```

Latencias entre nodos pedidas: A–B 20 ms, A–C 40 ms, B–C 25 ms. El script aplica cada valor como retardo de salida en **ambos** sentidos, de modo que el ida y vuelta medido con `ping` debe salir cerca de 40, 80 y 50 ms.

Datos y esquema:

```bash
python3 scripts/generar_distribuido.py                 # semilla 42 → scripts/datos_distribuido/ (no se versiona)
```

- `db/distribuido/schema.sql`: `users`, `courses`, `teacher_schedules` y `enrollments` (1 000 000 de filas).
- `db/distribuido/cargar_y_verificar.sql`: carga con `COPY` desde `/tmp/datos` y verifica tamaños y reparto.
- `db/distribuido/setup_fdw_s1_s2.sql`: `postgres_fdw` y las tablas particionadas `enrollments_s1` (hash por `student_id`) y `enrollments_s2` (lista por `region`), con una partición local en A y dos remotas en B y C.
- `db/distribuido/validar_consultas.sql`: consultas locales y multi-nodo, y comprobación de que S1 y S2 suman lo mismo.
- `scripts/benchmark_carga_mixta.py`: 70 % lecturas / 30 % escrituras, con modo de sesgo hacia un nodo.

Diseño, justificación y resultados medidos: [`docs/diseno-distribuido.md`](docs/diseno-distribuido.md) y la sección 7–8 del informe.

**Prueba de caída de un nodo:** `docker stop nodo_c`; las consultas sobre las tablas padre de S1 y S2 fallan con `could not connect to server "fdw_nodo_c"`, y las locales a A y B siguen funcionando. Volver a levantar con `docker start nodo_c`.

## Alcance y limitaciones conocidas

- Solo claves `int4` de una columna. Soporta igualdad y rango (`<`, `<=`, `=`, `>=`, `>`); devuelve todas las filas con claves duplicadas.
- Una clave por página de 8 KB: el índice ocupa unas 360 veces más que un B-tree y se construye en minutos con 1 000 000 de filas.
- Sin eliminación en el índice (`ambulkdelete` no hace nada), sin WAL propio, sin concurrencia completa ni `VACUUM` especializado. La rúbrica no los exigía.
- La altura de los nodos usa `rand()` sin semilla fija.
- En el escenario distribuido, la carga y el reparto de los datos están medidos; la replicación lógica, la comparación S1 contra S2 con carga 70/30 y la caída de un nodo están diseñadas o probadas manualmente pero sin mediciones repetidas. Detalle en la sección 10 del informe.

## Problemas frecuentes

| Problema | Solución |
|---|---|
| `knoo_pg` aparece como `Restarting` | `docker logs knoo_pg`; si es un volumen viejo, `docker compose down -v` y volver a levantar |
| `relation "bench_items" does not exist` | El volumen se creó antes de existir `init_skiplist.sql`; recrearlo con `down -v` |
| `relation "d2_1m" does not exist` | Falta el paso 5a (cargar D2) |
| `benchmark-runner.py` no conecta | Revisar `DB_CONFIG` (paso 5b) y que `knoo_pg` esté `Up` |
| `aplicar_latencias.sh` falla con «the input device is not a TTY» | Ejecutarlo desde una terminal interactiva |

## Créditos, recursos externos y uso de IA

- **Código propio del equipo:** extensión en C (`extension/`), Skip List independiente (`skiplistPrueba/`), generadores de datos y workloads, scripts de experimentación y análisis, esquema y scripts distribuidos.
- **Referencias de código:** código fuente de PostgreSQL 18, en particular `contrib/bloom`, como guía de la estructura de un método de acceso; documentación oficial de PostgreSQL; la función de comparación `btint4cmp` es del propio PostgreSQL.
- **Bibliotecas y herramientas:** Docker, imágenes oficiales `postgres:18` y `adminer`, NumPy, pandas, matplotlib, psycopg2.
- **Herramientas de IA:** [PENDIENTE: el equipo debe declarar qué herramientas de IA usó y para qué, como pide la rúbrica.]
- **Reparto según el historial de Git:** Skip List independiente, formato de páginas y registro del método de acceso (Leonardo); `skiplist_dump` y pruebas de inserción (Anibal); `amcostestimate`, Docker y benchmark inicial (Ariana); generadores de datos (Esteban); migración, integración de ramas y búsqueda (Mauricio).
- **Referencias:** W. Pugh, *Skip lists: a probabilistic alternative to balanced trees*, CACM 33(6), 1990.

## Aplicación Knoo (opcional)

Plataforma de tutorías migrada de MySQL a PostgreSQL. Requiere la base del paso 1 en marcha.

```bash
cd knooback && cp .env.example .env     # en PowerShell: copy .env.example .env
```

Contenido de `.env` (coincide con `docker-compose.yml`):

```
PGHOST=localhost
PGPORT=5432
PGDATABASE=knoo
PGUSER=knoo_user
PGPASSWORD=change_me_local_only
JWT_SECRET=una_frase_larga_y_aleatoria
PORT=5000
```

```bash
npm install && node index.js            # backend en http://localhost:5000
cd ../knoo && npm install && npm run dev # frontend, normalmente http://localhost:5173
```
