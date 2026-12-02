import psycopg2
import time
import csv
import os
import re

DB_CONFIG = {
    "dbname": "knoo",
    "user": "knoo_user",
    "password": "change_me_local_only",
    "host": "127.0.0.1",
    "port": "5432"
}

OUTPUT_FILE = "resultados/experimentos.csv"

VARIANTS = ["sinindice", "btree", "skiplist"]
TABLES = ["d2_100k", "d2_500k", "d2_1m"]
REPEAT_COUNT = 5

def get_connection():
    return psycopg2.connect(**DB_CONFIG)

def get_pg_info(cursor):
    cursor.execute("SELECT version();")
    version = cursor.fetchone()[0]
    cursor.execute("SHOW shared_buffers;")
    sb = cursor.fetchone()[0]
    cursor.execute("SHOW work_mem;")
    wm = cursor.fetchone()[0]
    return version, f"shared_buffers={sb}; work_mem={wm}"

def setup_index(cursor, table_name, variant):
    cursor.execute(f"DROP INDEX IF EXISTS idx_{table_name}_valor;")
    
    start_time = time.time()
    if variant == "btree":
        cursor.execute(f"CREATE INDEX idx_{table_name}_valor ON {table_name}(valor);")
    elif variant == "skiplist":
        cursor.execute(f"CREATE INDEX idx_{table_name}_valor ON {table_name} USING skiplist(valor);")
    creation_time_ms = (time.time() - start_time) * 1000
    
    if variant != "sinindice":
        cursor.execute(f"SELECT pg_relation_size('idx_{table_name}_valor');")
        index_size_bytes = cursor.fetchone()[0]
    else:
        index_size_bytes = 0
        
    return creation_time_ms, index_size_bytes

def warm_up(cursor, table_name):
    cursor.execute(f"SELECT COUNT(*) FROM {table_name} WHERE valor = -1;")
    cursor.fetchone()

def run_w1_w2_w4(cursor, table_name):
    del cursor.connection.notices[:]
    
    query_do = f"""
    DO $$
    DECLARE
        t_start timestamp;
        t_w1 double precision := 0;
        t_w2 double precision := 0;
        t_w4 double precision := 0;
        i int;
    BEGIN
        -- W1: Point Lookups
        FOR i IN 1..1000 LOOP
            t_start := clock_timestamp();
            PERFORM * FROM {table_name} WHERE valor = i * 100;
            t_w1 := t_w1 + (EXTRACT(EPOCH FROM (clock_timestamp() - t_start)) * 1000);
        END LOOP;

        -- W2: Range Queries (Cortos)
        FOR i IN 1..1000 LOOP
            t_start := clock_timestamp();
            PERFORM * FROM {table_name} WHERE valor BETWEEN i * 100 AND (i * 100 + 50);
            t_w2 := t_w2 + (EXTRACT(EPOCH FROM (clock_timestamp() - t_start)) * 1000);
        END LOOP;

        -- W4: Range Queries (Largos)
        FOR i IN 1..500 LOOP
            t_start := clock_timestamp();
            PERFORM * FROM {table_name} WHERE valor BETWEEN i * 200 AND (i * 200 + 500);
            t_w4 := t_w4 + (EXTRACT(EPOCH FROM (clock_timestamp() - t_start)) * 1000);
        END LOOP;

        RAISE NOTICE 'W1_MS:% W2_MS:% W4_MS:%', t_w1, t_w2, t_w4;
    END $$;
    """
    cursor.execute(query_do)
    
    notices_text = "".join(cursor.connection.notices)
    match = re.search(r'W1_MS:([\d\.]+)\s+W2_MS:([\d\.]+)\s+W4_MS:([\d\.]+)', notices_text)
    
    if match:
        w1_ms = float(match.group(1))
        w2_ms = float(match.group(2))
        w4_ms = float(match.group(3))
    else:
        raise ValueError(f"Error parseando NOTICE: {notices_text}")

    return w1_ms, w2_ms, w4_ms

def run_w3_insert_and_restore(cursor, table_name):
    tag_val = -999999
    start_time = time.time()
    cursor.execute(f"""
        INSERT INTO {table_name} (valor)
        SELECT {tag_val} FROM generate_series(1, 1000);
    """)
    w3_ms = (time.time() - start_time) * 1000
    cursor.execute(f"DELETE FROM {table_name} WHERE valor = {tag_val};")
    return w3_ms

def run_experiments():
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    conn = get_connection()
    conn.autocommit = True
    cursor = conn.cursor()

    pg_version, pg_config = get_pg_info(cursor)

    headers = [
        "pg_version", "pg_config", "tabla", "variante", "repeticion", 
        "tiempo_creacion_idx_ms", "size_bytes_idx", 
        "w1_ms", "w2_ms", "w3_insert_ms", "w4_ms"
    ]

    with open(OUTPUT_FILE, mode="w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(headers)

        for table_name in TABLES:
            for variant in VARIANTS:
                for rep in range(1, REPEAT_COUNT + 1):
                    print(f"Ejecutando {table_name} -> Variante: {variant} | Repetición: {rep}/{REPEAT_COUNT}")
                    
                    creation_ms, idx_size = setup_index(cursor, table_name, variant)
                    warm_up(cursor, table_name)
                    
                    w1_ms, w2_ms, w4_ms = run_w1_w2_w4(cursor, table_name)
                    w3_ms = run_w3_insert_and_restore(cursor, table_name)

                    writer.writerow([
                        pg_version, pg_config, table_name, variant, rep,
                        f"{creation_ms:.2f}", idx_size,
                        f"{w1_ms:.2f}", f"{w2_ms:.2f}", f"{w3_ms:.2f}", f"{w4_ms:.2f}"
                    ])
                    f.flush()

            cursor.execute(f"DROP INDEX IF EXISTS idx_{table_name}_valor;")

    cursor.close()
    conn.close()
    print(f"\n[OK] ¡Matriz completa de experimentos ejecutada! Resultados guardados en: {OUTPUT_FILE}")

if __name__ == "__main__":
    run_experiments()
