-- db/distribuido/cargar_y_verificar.sql
-- Carga los CSV generados por scripts/generar_distribuido.py (copiados a /tmp/datos
-- dentro del contenedor) y verifica tamaños, integridad y reparto por fragmento.
-- Uso:
--   docker cp scripts/datos_distribuido knoo_pg:/tmp/datos
--   docker exec -i knoo_pg psql -U knoo_user -d distribuido < db/distribuido/cargar_y_verificar.sql

\set ON_ERROR_STOP on
\timing on

COPY users             FROM '/tmp/datos/users.csv'             WITH (FORMAT csv, HEADER true);
COPY courses           FROM '/tmp/datos/courses.csv'           WITH (FORMAT csv, HEADER true);
COPY teacher_schedules FROM '/tmp/datos/teacher_schedules.csv' WITH (FORMAT csv, HEADER true);
COPY enrollments       FROM '/tmp/datos/enrollments.csv'       WITH (FORMAT csv, HEADER true);
ANALYZE;

\echo '=== 1. Tamaños (esperado: 100500 / 500 / 2500 / 1000000) ==='
SELECT 'users' AS tabla, count(*) FROM users
UNION ALL SELECT 'courses', count(*) FROM courses
UNION ALL SELECT 'teacher_schedules', count(*) FROM teacher_schedules
UNION ALL SELECT 'enrollments', count(*) FROM enrollments;

\echo '=== 2. Estrategia S1: reparto por hash (student_id % 3) ==='
SELECT student_id % 3 AS nodo, count(*) AS matriculas FROM enrollments GROUP BY 1 ORDER BY 1;

\echo '=== 3. Estrategia S2: reparto por región del estudiante ==='
SELECT u.region AS nodo, count(*) AS matriculas
FROM enrollments e JOIN users u ON u.id = e.student_id GROUP BY 1 ORDER BY 1;

\echo '=== 4. Matrículas en cursos de OTRA región (esperado ~20 %) ==='
SELECT round(100.0 * count(*) FILTER (WHERE c.region <> u.region) / count(*), 1) AS pct_fuera_de_region
FROM enrollments e
JOIN users u   ON u.id = e.student_id
JOIN courses c ON c.id = e.course_id;

\echo '=== 5. Coherencia docente/horario/curso (esperado 0) ==='
SELECT count(*) AS incoherentes
FROM enrollments e JOIN teacher_schedules s ON s.id = e.schedule_id
WHERE s.teacher_id <> e.teacher_id OR s.course_id <> e.course_id;

\echo '=== 6. Tamaño en disco de la base ==='
SELECT pg_size_pretty(pg_database_size(current_database())) AS tamano_base,
       pg_size_pretty(pg_total_relation_size('enrollments'))  AS tamano_enrollments;
