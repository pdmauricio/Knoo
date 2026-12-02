import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os

CSV_FILE = "resultados/experimentos.csv"
OUTPUT_DIR = "resultados/"

def procesar_y_graficar():
    if not os.path.exists(CSV_FILE):
        print(f"Error: No se encontró {CSV_FILE}")
        return

    df = pd.read_csv(CSV_FILE)
    
    cols_num = ["tiempo_creacion_idx_ms", "size_bytes_idx", "w1_ms", "w2_ms", "w3_insert_ms", "w4_ms"]
    for col in cols_num:
        df[col] = pd.to_numeric(df[col], errors='coerce')

    medianas = df.groupby(["tabla", "variante"])[cols_num].median().reset_index()
    
    orden_tablas = {"d2_100k": 100000, "d2_500k": 500000, "d2_1m": 1000000}
    medianas["volumen"] = medianas["tabla"].map(orden_tablas)
    medianas = medianas.sort_values(by=["volumen", "variante"])

    medianas.to_csv(os.path.join(OUTPUT_DIR, "medianas_experimentos.csv"), index=False)

    plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
    colors = {"sinindice": "#e74c3c", "btree": "#2ecc71", "skiplist": "#3498db"}
    markers = {"sinindice": "o", "btree": "s", "skiplist": "^"}

    volumenes_label = ["100K", "500K", "1M"]
    x = np.array([100000, 500000, 1000000])

    # 1. Gráfico: Tiempo de Construcción
    plt.figure(figsize=(8, 5))
    for var in ["btree", "skiplist"]:
        sub = medianas[medianas["variante"] == var]
        plt.plot(sub["volumen"], sub["tiempo_creacion_idx_ms"], label=var, color=colors[var], marker=markers[var], linewidth=2)
    plt.title("Tiempo de Construcción del Índice vs Volumen", fontsize=12, fontweight='bold')
    plt.xlabel("Volumen de Datos (filas)")
    plt.ylabel("Tiempo (ms)")
    plt.xticks(x, volumenes_label)
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "grafico_construccion.png"))
    plt.close()

    # 2. Gráfico: Tamaño del Índice
    plt.figure(figsize=(8, 5))
    for var in ["btree", "skiplist"]:
        sub = medianas[medianas["variante"] == var]
        size_mb = sub["size_bytes_idx"] / (1024 * 1024)
        plt.plot(sub["volumen"], size_mb, label=var, color=colors[var], marker=markers[var], linewidth=2)
    plt.title("Tamaño de Almacenamiento del Índice vs Volumen", fontsize=12, fontweight='bold')
    plt.xlabel("Volumen de Datos (filas)")
    plt.ylabel("Tamaño (MB)")
    plt.xticks(x, volumenes_label)
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "grafico_tamano.png"))
    plt.close()

    # 3. Gráfico: Búsqueda Puntual (W1)
    plt.figure(figsize=(8, 5))
    for var in ["sinindice", "btree", "skiplist"]:
        sub = medianas[medianas["variante"] == var]
        plt.plot(sub["volumen"], sub["w1_ms"], label=var, color=colors[var], marker=markers[var], linewidth=2)
    plt.title("Tiempo de Búsqueda Puntual (W1: 1000 Lookups) vs Volumen", fontsize=12, fontweight='bold')
    plt.xlabel("Volumen de Datos (filas)")
    plt.ylabel("Tiempo Acumulado (ms)")
    plt.yscale("log")
    plt.xticks(x, volumenes_label)
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "grafico_busqueda_w1.png"))
    plt.close()

    # 4. Gráfico: Inserción (W3)
    plt.figure(figsize=(8, 5))
    for var in ["sinindice", "btree", "skiplist"]:
        sub = medianas[medianas["variante"] == var]
        plt.plot(sub["volumen"], sub["w3_insert_ms"], label=var, color=colors[var], marker=markers[var], linewidth=2)
    plt.title("Tiempo de Inserción (W3: 1000 Inserts) vs Volumen", fontsize=12, fontweight='bold')
    plt.xlabel("Volumen de Datos (filas)")
    plt.ylabel("Tiempo Acumulado (ms)")
    plt.xticks(x, volumenes_label)
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "grafico_insercion_w3.png"))
    plt.close()

    print("\n[OK] Análisis completado. Medianas y gráficos guardados en 'resultados/'.")

if __name__ == "__main__":
    procesar_y_graficar()