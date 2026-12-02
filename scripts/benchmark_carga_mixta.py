import psycopg2
import time
import random
import threading
from concurrent.futures import ThreadPoolExecutor

# Configuración de conexiones a los nodos
NODES = {
    'nodo_a': {'host': 'localhost', 'port': 5432, 'db': 'distribuido', 'user': 'admin', 'pass': 'password123'},
    'nodo_b': {'host': 'localhost', 'port': 5433, 'db': 'distribuido', 'user': 'admin', 'pass': 'password123'},
    'nodo_c': {'host': 'localhost', 'port': 5434, 'db': 'distribuido', 'user': 'admin', 'pass': 'password123'}
}

def get_connection(node_name):
    cfg = NODES[node_name]
    return psycopg2.connect(host=cfg['host'], port=cfg['port'], dbname=cfg['db'], user=cfg['user'], password=cfg['pass'])

def worker_workload(thread_id, strategy='S1', target_node='nodo_a', skew=False, total_ops=1000):
    conn = get_connection(target_node)
    cursor = conn.cursor()
    reads, writes, errors = 0, 0, 0
    start_time = time.time()

    for i in range(total_ops):
        # 70% Lecturas (0.0 a 0.7) / 30% Escrituras (0.7 a 1.0)
        op_type = random.random()
        
        # Generar student_id con o sin sesgo (skew towards nodo_a / p0)
        if skew:
            student_id = random.randint(1, 1000) * 3  # Sesgado a Residuo 0 (Nodo A)
        else:
            student_id = random.randint(1, 100500)

        try:
            if op_type < 0.7:  # LECTURA
                if random.random() < 0.5:
                    # Consulta Local (Pushdown a partición local)
                    cursor.execute(f"SELECT * FROM enrollments_{strategy.lower()} WHERE student_id = %s;", (student_id,))
                else:
                    # Consulta Multi-nodo (Cross-node scan)
                    cursor.execute(f"SELECT course_id, COUNT(*) FROM enrollments_{strategy.lower()} WHERE student_id BETWEEN %s AND %s GROUP BY course_id;", (student_id, student_id + 50))
                cursor.fetchall()
                reads += 1
            else:  # ESCRITURA
                new_id = random.randint(1000001, 9999999)
                cursor.execute(
                    f"INSERT INTO enrollments_{strategy.lower()} (id, student_id, course_id, teacher_id, schedule_id, enrolled_at" +
                    (", region" if strategy == 'S2' else "") + 
                    f") VALUES (%s, %s, %s, %s, %s, NOW()" + (", 0" if strategy == 'S2' else "") + ");",
                    (new_id, student_id, random.randint(1, 500), random.randint(1, 100500), random.randint(1, 2500))
                )
                conn.commit()
                writes += 1
        except Exception as e:
            conn.rollback()
            errors += 1

    conn.close()
    elapsed = time.time() - start_time
    return reads, writes, errors, elapsed

print("=== GENERADOR DE CARGA MIXTA (70% READS / 30% WRITES) ===")
# Ejemplo de ejecución con 10 hilos concurrentes
with ThreadPoolExecutor(max_workers=10) as executor:
    futures = [executor.submit(worker_workload, i, 'S1', 'nodo_a', False, 100) for i in range(10)]
    results = [f.result() for f in futures]

total_r = sum(r[0] for r in results)
total_w = sum(r[1] for r in results)
total_err = sum(r[2] for r in results)
max_t = max(r[3] for r in results)

print(f"Resultados: Lecturas={total_r}, Escrituras={total_w}, Errores={total_err}, Tiempo={max_t:.2f}s, Throughput={(total_r+total_w)/max_t:.2f} ops/sec")