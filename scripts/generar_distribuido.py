#!/usr/bin/env python3
"""
scripts/generar_distribuido.py

Genera, de forma reproducible, los datos del escenario distribuido (Etapa II):
4 relaciones vinculadas, con 1 000 000 de filas en la relación principal (enrollments).

Uso:
    python3 scripts/generar_distribuido.py            # semilla 42
    python3 scripts/generar_distribuido.py --seed 7

Salida (carpeta scripts/datos_distribuido/, no se versiona):
    courses.csv, users.csv, teacher_schedules.csv, enrollments.csv

Parámetros del modelo (documentar en docs/diseno-distribuido.md):
    - 3 regiones (0, 1, 2), una por nodo en la estrategia S2.
    - 100 000 estudiantes y 500 docentes; 500 cursos; 5 horarios por curso.
    - Cada estudiante se matricula en 10 cursos DISTINTOS -> 1 000 000 de matrículas.
    - El 80 % de las matrículas son en cursos de la región del estudiante y el 20 %
      en cursos de otra región (sirven para generar consultas que cruzan nodos).
Solo usa la biblioteca estándar de Python (no requiere NumPy).
"""
import argparse
import csv
import os
import random
import sys
import time
from datetime import datetime, timedelta

N_REGIONES = 3
N_ESTUDIANTES = 100_000
N_DOCENTES = 500
N_CURSOS = 500
HORARIOS_POR_CURSO = 5
MATRICULAS_POR_ESTUDIANTE = 10
PROB_FUERA_DE_REGION = 0.20

DIAS = ["Lunes", "Martes", "Miercoles", "Jueves", "Viernes", "Sabado"]
INICIO_ANIO = datetime(2026, 1, 1)
SEGUNDOS_ANIO = 365 * 24 * 3600


def escribir(ruta, cabecera, filas):
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(cabecera)
        w.writerows(filas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "datos_distribuido"))
    args = ap.parse_args()

    rng = random.Random(args.seed)
    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()

    # ---- courses: id 1..N_CURSOS, region = id % 3 -------------------------------
    cursos = [(c, f"Curso {c}", f"Descripcion del curso {c}", c % N_REGIONES)
              for c in range(1, N_CURSOS + 1)]
    cursos_por_region = {r: [c[0] for c in cursos if c[3] == r] for r in range(N_REGIONES)}

    # ---- users: estudiantes 1..N_ESTUDIANTES, docentes a continuacion ----------
    usuarios = []
    for i in range(1, N_ESTUDIANTES + 1):
        usuarios.append((i, f"estudiante{i}@knoo.test", f"Estudiante {i}", "estudiante", rng.randrange(N_REGIONES)))
    docentes_por_region = {r: [] for r in range(N_REGIONES)}
    for j in range(1, N_DOCENTES + 1):
        uid = N_ESTUDIANTES + j
        reg = rng.randrange(N_REGIONES)
        docentes_por_region[reg].append(uid)
        usuarios.append((uid, f"docente{j}@knoo.test", f"Docente {j}", "docente", reg))
    for r in range(N_REGIONES):  # por si alguna region quedara sin docentes
        if not docentes_por_region[r]:
            docentes_por_region[r].append(N_ESTUDIANTES + 1 + r)

    # ---- teacher_schedules: HORARIOS_POR_CURSO por curso -------------------------
    horarios = []
    horarios_por_curso = {}
    hid = 0
    for (cid, _n, _d, creg) in cursos:
        horarios_por_curso[cid] = []
        for _ in range(HORARIOS_POR_CURSO):
            hid += 1
            docente = rng.choice(docentes_por_region[creg])
            dia = rng.choice(DIAS)
            h = rng.randrange(8, 18)
            horarios.append((hid, docente, cid, dia, f"{h:02d}:00:00", f"{h + 2:02d}:00:00"))
            horarios_por_curso[cid].append((hid, docente))

    # ---- enrollments: 10 cursos distintos por estudiante -------------------------
    def filas_matriculas():
        eid = 0
        region_est = {u[0]: u[4] for u in usuarios[:N_ESTUDIANTES]}
        for sid in range(1, N_ESTUDIANTES + 1):
            reg = region_est[sid]
            otras = [c for r in range(N_REGIONES) if r != reg for c in cursos_por_region[r]]
            k_fuera = sum(1 for _ in range(MATRICULAS_POR_ESTUDIANTE) if rng.random() < PROB_FUERA_DE_REGION)
            elegidos = rng.sample(cursos_por_region[reg], MATRICULAS_POR_ESTUDIANTE - k_fuera)
            elegidos += rng.sample(otras, k_fuera)
            for cid in elegidos:
                eid += 1
                hor_id, docente = rng.choice(horarios_por_curso[cid])
                ts = INICIO_ANIO + timedelta(seconds=rng.randrange(SEGUNDOS_ANIO))
                yield (eid, sid, cid, docente, hor_id, ts.strftime("%Y-%m-%d %H:%M:%S"))

    escribir(os.path.join(args.out, "courses.csv"), ["id", "name", "description", "region"], cursos)
    escribir(os.path.join(args.out, "users.csv"), ["id", "email", "name", "role", "region"], usuarios)
    escribir(os.path.join(args.out, "teacher_schedules.csv"),
             ["id", "teacher_id", "course_id", "day_of_week", "start_time", "end_time"], horarios)
    n_mat = 0
    pares = set()
    with open(os.path.join(args.out, "enrollments.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "student_id", "course_id", "teacher_id", "schedule_id", "enrolled_at"])
        for fila in filas_matriculas():
            w.writerow(fila)
            pares.add((fila[1], fila[2]))
            n_mat += 1

    assert len(pares) == n_mat, "hay matriculas repetidas (student_id, course_id)"
    print(f"semilla={args.seed}  carpeta={args.out}")
    print(f"courses={len(cursos)}  users={len(usuarios)}  teacher_schedules={len(horarios)}  enrollments={n_mat}")
    print(f"pares (student_id, course_id) unicos: {len(pares)}")
    print(f"tiempo: {time.time() - t0:.1f} s")
    if n_mat != N_ESTUDIANTES * MATRICULAS_POR_ESTUDIANTE:
        sys.exit("ERROR: la relacion principal no tiene el tamano esperado")


if __name__ == "__main__":
    main()
