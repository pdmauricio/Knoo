-- 1. Habilitar extensión postgres_fdw
CREATE EXTENSION IF NOT EXISTS postgres_fdw;

-- 2. Configurar Servidores Remotos en cada nodo (Ejemplo desde Nodo A hacia B y C)
-- En Nodo A (172.28.0.2):
CREATE SERVER IF NOT EXISTS fdw_nodo_b FOREIGN DATA WRAPPER postgres_fdw OPTIONS (host '172.28.0.3', dbname 'distribuido', port '5432');
CREATE SERVER IF NOT EXISTS fdw_nodo_c FOREIGN DATA WRAPPER postgres_fdw OPTIONS (host '172.28.0.4', dbname 'distribuido', port '5432');

CREATE USER MAPPING IF NOT EXISTS FOR admin SERVER fdw_nodo_b OPTIONS (user 'admin', password 'password123');
CREATE USER MAPPING IF NOT EXISTS FOR admin SERVER fdw_nodo_c OPTIONS (user 'admin', password 'password123');

--------------------------------------------------------------------------------
-- ESTRATEGIA S1: Partición Declarativa por Hash (student_id % 3)
--------------------------------------------------------------------------------
DROP TABLE IF EXISTS enrollments_s1 CASCADE;
CREATE TABLE enrollments_s1 (
    id          integer   NOT NULL,
    student_id  integer   NOT NULL,
    course_id   integer   NOT NULL,
    teacher_id  integer   NOT NULL,
    schedule_id integer   NOT NULL,
    enrolled_at timestamp NOT NULL
) PARTITION BY HASH (student_id);

-- Partición local (Nodo A - Residuo 0)
CREATE TABLE enrollments_s1_p0 PARTITION OF enrollments_s1 FOR VALUES WITH (MODULUS 3, REMAINDER 0);

-- Particiones remotas via FDW (Nodos B y C - Residuos 1 y 2)
CREATE FOREIGN TABLE enrollments_s1_p1 PARTITION OF enrollments_s1 FOR VALUES WITH (MODULUS 3, REMAINDER 1)
SERVER fdw_nodo_b OPTIONS (table_name 'enrollments_s1_p1');

CREATE FOREIGN TABLE enrollments_s1_p2 PARTITION OF enrollments_s1 FOR VALUES WITH (MODULUS 3, REMAINDER 2)
SERVER fdw_nodo_c OPTIONS (table_name 'enrollments_s1_p2');

--------------------------------------------------------------------------------
-- ESTRATEGIA S2: Partición Declarativa por Región (users.region = 0, 1, 2)
--------------------------------------------------------------------------------
DROP TABLE IF EXISTS enrollments_s2 CASCADE;
CREATE TABLE enrollments_s2 (
    id          integer   NOT NULL,
    student_id  integer   NOT NULL,
    course_id   integer   NOT NULL,
    teacher_id  integer   NOT NULL,
    schedule_id integer   NOT NULL,
    enrolled_at timestamp NOT NULL,
    region      smallint  NOT NULL
) PARTITION BY LIST (region);

-- Partición local (Nodo A - Región 0)
CREATE TABLE enrollments_s2_r0 PARTITION OF enrollments_s2 FOR VALUES IN (0);

-- Particiones remotas via FDW (Nodos B y C - Regiones 1 y 2)
CREATE FOREIGN TABLE enrollments_s2_r1 PARTITION OF enrollments_s2 FOR VALUES IN (1)
SERVER fdw_nodo_b OPTIONS (table_name 'enrollments_s2_r1');

CREATE FOREIGN TABLE enrollments_s2_r2 PARTITION OF enrollments_s2 FOR VALUES IN (2)
SERVER fdw_nodo_c OPTIONS (table_name 'enrollments_s2_r2');
