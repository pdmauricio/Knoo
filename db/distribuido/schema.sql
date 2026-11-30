-- db/distribuido/schema.sql
-- Esquema del escenario distribuido (Etapa II). Se carga en una base APARTE
-- (por ejemplo, "distribuido"), no en la base "knoo" de la aplicación.
-- Mismas 4 relaciones de Knoo; se agrega "region" en users y courses para poder
-- fragmentar por localidad (estrategia S2 del diseño).
--
-- Nota: las claves foráneas sirven para validar la integridad de los datos en UNA
-- sola base. Al repartir fragmentos entre nodos (I-7) no se pueden mantener las
-- claves foráneas que apuntan a tablas de otro nodo: documentarlo en el diseño.

DROP TABLE IF EXISTS enrollments, teacher_schedules, courses, users CASCADE;

CREATE TABLE users (
    id      integer      PRIMARY KEY,
    email   varchar(255) NOT NULL UNIQUE,
    name    varchar(150) NOT NULL,
    role    varchar(20)  NOT NULL,          -- 'estudiante' | 'docente'
    region  smallint     NOT NULL           -- 0, 1, 2
);

CREATE TABLE courses (
    id          integer      PRIMARY KEY,
    name        varchar(150) NOT NULL,
    description text,
    region      smallint     NOT NULL
);

CREATE TABLE teacher_schedules (
    id          integer     PRIMARY KEY,
    teacher_id  integer     NOT NULL REFERENCES users(id),
    course_id   integer     NOT NULL REFERENCES courses(id),
    day_of_week varchar(20) NOT NULL,
    start_time  time        NOT NULL,
    end_time    time        NOT NULL
);

CREATE TABLE enrollments (                   -- relación principal: 1 000 000 de filas
    id          integer   PRIMARY KEY,
    student_id  integer   NOT NULL REFERENCES users(id),
    course_id   integer   NOT NULL REFERENCES courses(id),
    teacher_id  integer   NOT NULL REFERENCES users(id),
    schedule_id integer   NOT NULL REFERENCES teacher_schedules(id),
    enrolled_at timestamp NOT NULL,
    UNIQUE (student_id, course_id)
);
