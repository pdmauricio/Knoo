-- scripts/cargar_d2.sql
-- Carga con COPY los datasets D2 (100k, 500k y 1M) en las tablas d2_100k, d2_500k y d2_1m
-- (columna valor int) y verifica que los conteos sean exactos.
--
-- Uso (desde la raíz del repositorio):
--   docker cp scripts/datasets knoo_pg:/tmp/datasets
--   docker exec -i knoo_pg psql -U knoo_user -d knoo < scripts/cargar_d2.sql

\set ON_ERROR_STOP on
\timing on

DROP TABLE IF EXISTS d2_100k, d2_500k, d2_1m;

CREATE TABLE d2_100k (valor INT NOT NULL);
CREATE TABLE d2_500k (valor INT NOT NULL);
CREATE TABLE d2_1m   (valor INT NOT NULL);

\echo '=== 1. Cargando datasets D2 con COPY ==='
\copy d2_100k (valor) FROM '/home/leo/Knoo/scripts/datasets/D2_random_100k.csv' WITH (FORMAT csv, HEADER true);
\copy d2_500k (valor) FROM '/home/leo/Knoo/scripts/datasets/D2_random_500k.csv' WITH (FORMAT csv, HEADER true);
\copy d2_1m   (valor) FROM '/home/leo/Knoo/scripts/datasets/D2_random_1M.csv'   WITH (FORMAT csv, HEADER true);

ANALYZE d2_100k;
ANALYZE d2_500k;
ANALYZE d2_1m;

\echo '=== 2. Resumen de conteos y rangos cargados ==='
SELECT 'd2_100k' AS tabla, COUNT(*) AS filas, COUNT(DISTINCT valor) AS unicos, MIN(valor) AS min_val, MAX(valor) AS max_val FROM d2_100k
UNION ALL
SELECT 'd2_500k',          COUNT(*),          COUNT(DISTINCT valor),           MIN(valor),            MAX(valor)            FROM d2_500k
UNION ALL
SELECT 'd2_1m',            COUNT(*),          COUNT(DISTINCT valor),           MIN(valor),            MAX(valor)            FROM d2_1m;

\echo '=== 3. Verificación estricta de conteos ==='
DO $$
DECLARE
    c_100k INT;
    c_500k INT;
    c_1m   INT;
BEGIN
    SELECT COUNT(*) INTO c_100k FROM d2_100k;
    SELECT COUNT(*) INTO c_500k FROM d2_500k;
    SELECT COUNT(*) INTO c_1m   FROM d2_1m;

    IF c_100k <> 100000 THEN
        RAISE EXCEPTION 'Conteo incorrecto en d2_100k: esperado 100000, obtenido %', c_100k;
    END IF;
    IF c_500k <> 500000 THEN
        RAISE EXCEPTION 'Conteo incorrecto en d2_500k: esperado 500000, obtenido %', c_500k;
    END IF;
    IF c_1m <> 1000000 THEN
        RAISE EXCEPTION 'Conteo incorrecto en d2_1m: esperado 1000000, obtenido %', c_1m;
    END IF;

    RAISE NOTICE 'OK - Conteos verificados: d2_100k=%, d2_500k=%, d2_1m=%', c_100k, c_500k, c_1m;
END $$;