\timing on

\echo '========================================================================'
\echo '1. CONTEO TOTAL DE MATRÍCULAS (Esperado: 1,000,000 en S1 y S2)'
\echo '========================================================================'
SELECT 'S1 (Hash)' AS estrategia, count(*) AS total_filas FROM enrollments_s1
UNION ALL
SELECT 'S2 (Region)' AS estrategia, count(*) AS total_filas FROM enrollments_s2;

\echo '========================================================================'
\echo '2. PRUEBA DE CONSULTA LOCAL (Single-Node Pushdown)'
\echo 'Filtra por un estudiante especifico de la particion local (student_id = 3)'
\echo '========================================================================'
\echo '-> Estrategia S1 (Consulta Local):'
EXPLAIN ANALYZE
SELECT e.id, e.student_id, u.name AS estudiante, c.name AS curso
FROM enrollments_s1 e
JOIN users u ON u.id = e.student_id
JOIN courses c ON c.id = e.course_id
WHERE e.student_id = 3;

\echo '-> Estrategia S2 (Consulta Local - Region 0):'
EXPLAIN ANALYZE
SELECT e.id, e.student_id, u.name AS estudiante, c.name AS curso
FROM enrollments_s2 e
JOIN users u ON u.id = e.student_id
JOIN courses c ON c.id = e.course_id
WHERE e.region = 0 AND e.student_id = 3;

\echo '========================================================================'
\echo '3. PRUEBA DE CONSULTA MULTI-NODO (Distributed Cross-Node Scan)'
\echo 'Consulta agregada que escanea todas las particiones (locales y remotas)'
\echo '========================================================================'
\echo '-> Estrategia S1 (Conteo multi-nodo por curso):'
SELECT c.name AS curso, count(e.id) AS total_matriculados
FROM enrollments_s1 e
JOIN courses c ON c.id = e.course_id
WHERE c.id IN (1, 2, 3)
GROUP BY c.name
ORDER BY c.name;

\echo '-> Estrategia S2 (Conteo multi-nodo por curso):'
SELECT c.name AS curso, count(e.id) AS total_matriculados
FROM enrollments_s2 e
JOIN courses c ON c.id = e.course_id
WHERE c.id IN (1, 2, 3)
GROUP BY c.name
ORDER BY c.name;

\echo '========================================================================'
\echo '4. VERIFICACIÓN DE IDENTIDAD DE CONTEOS ENTRE S1 Y S2'
\echo '========================================================================'
SELECT 
    (SELECT count(*) FROM enrollments_s1) AS conteo_s1,
    (SELECT count(*) FROM enrollments_s2) AS conteo_s2,
    CASE 
        WHEN (SELECT count(*) FROM enrollments_s1) = (SELECT count(*) FROM enrollments_s2) 
        THEN 'ÉXITO: Conteos idénticos' 
        ELSE 'ERROR: Desfase en conteos' 
    END AS estado_validacion;
