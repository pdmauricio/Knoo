#!/usr/bin/env python3
"""
scripts/generar_workloads.py

Genera con semillas fijas y documentadas los archivos de operaciones reutilizables
para las tres variantes del benchmark (sin índice / B-tree / Skip List):
  - W1: 10 000 claves existentes en D2
  - W2: 10 000 claves ausentes en D2 (rango 1..4N)
  - W3: 10 % de claves nuevas (ausentes en D2, rango 1..4N) para inserciones
  - W4: 1 000 rangos de ancho ~400 (~100 resultados esperados con densidad 1/4)
  - D3: 10 000 claves de consulta con distribución Zipf (alpha=1.5)

Uso (desde la raíz del repositorio):
    python3 scripts/generar_workloads.py
"""

import bisect
import csv
import random
from pathlib import Path

# ==============================================================================
# SEMILLAS FIJAS Y DOCUMENTADAS (mismos workloads para las tres variantes)
# ==============================================================================
SEEDS = {
    "W1_existentes": 1001,
    "W2_ausentes":   2002,
    "W3_nuevas":     3003,
    "W4_rangos":     4004,
    "D3_zipf":       5005,
}

# Parámetros de los workloads
NUM_W1 = 10_000          # Claves existentes
NUM_W2 = 10_000          # Claves ausentes en [1..4N]
W3_RATIO = 0.10          # 10 % de claves nuevas respecto a N
NUM_W4 = 1_000           # Cantidad de rangos
W4_ANCHO = 400           # Ancho ~400 en valor (~100 resultados en D2)
NUM_D3_QUERIES = 10_000  # Consultas Zipf para D3
ZIPF_ALPHA = 1.5         # Mismo parámetro de sesgo que generate_datasets.py

DATASETS_DIR = Path("scripts/datasets")
OUTPUT_DIR = Path("scripts/workloads")

SIZES = {
    "100k": 100_000,
    "500k": 500_000,
    "1M":   1_000_000,
}


def leer_claves_csv(ruta: Path) -> list[int]:
    """Lee la primera columna entera de un CSV (omite cabecera 'value' si existe)."""
    claves = []
    with ruta.open("r", encoding="utf-8") as f:
        reader = csv.reader(f)
        for fila in reader:
            if not fila:
                continue
            try:
                claves.append(int(fila[0].strip()))
            except ValueError:
                continue
    return claves


def guardar_csv_columna(ruta: Path, encabezado: str, valores: list[int]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([encabezado])
        writer.writerows([[v] for v in valores])


def guardar_csv_rangos(ruta: Path, rangos: list[tuple[int, int]]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["valor_min", "valor_max"])
        writer.writerows(rangos)


def generar_w1(claves_d2: list[int], seed: int) -> list[int]:
    """W1: 10 000 claves existentes muestreadas sin reemplazo de D2."""
    rng = random.Random(seed)
    return rng.sample(claves_d2, NUM_W1)


def generar_w2(conjunto_d2: set[int], n: int, seed: int) -> list[int]:
    """W2: 10 000 claves ausentes dentro del rango [1..4N]."""
    rng = random.Random(seed)
    max_val = 4 * n
    ausentes = []
    usadas = set()
    while len(ausentes) < NUM_W2:
        candidato = rng.randint(1, max_val)
        if candidato not in conjunto_d2 and candidato not in usadas:
            usadas.add(candidato)
            ausentes.append(candidato)
    return ausentes


def generar_w3(conjunto_d2: set[int], n: int, seed: int) -> list[int]:
    """W3: 10 % de claves nuevas (no presentes en D2) dentro de [1..4N]."""
    rng = random.Random(seed)
    cantidad = int(n * W3_RATIO)
    max_val = 4 * n
    nuevas = []
    usadas = set()
    while len(nuevas) < cantidad:
        candidato = rng.randint(1, max_val)
        if candidato not in conjunto_d2 and candidato not in usadas:
            usadas.add(candidato)
            nuevas.append(candidato)
    return nuevas


def generar_w4(n: int, seed: int) -> list[tuple[int, int]]:
    """W4: 1 000 rangos de ancho ~400 en [1..4N] (~100 resultados esperados)."""
    rng = random.Random(seed)
    max_inicio = (4 * n) - W4_ANCHO
    rangos = []
    for _ in range(NUM_W4):
        inicio = rng.randint(1, max_inicio)
        fin = inicio + W4_ANCHO - 1
        rangos.append((inicio, fin))
    return rangos


def generar_consultas_zipf_d3(claves_d3: list[int], seed: int, alpha: float = ZIPF_ALPHA) -> list[int]:
    """
    Genera NUM_D3_QUERIES claves de consulta con distribución Zipf (alpha=1.5)
    sobre las claves únicas ordenadas de D3.
    """
    rng = random.Random(seed)
    unicas = sorted(set(claves_d3))
    k = len(unicas)

    cdf = []
    acum = 0.0
    for rank in range(1, k + 1):
        acum += 1.0 / (rank ** alpha)
        cdf.append(acum)

    consultas = []
    for _ in range(NUM_D3_QUERIES):
        u = rng.random() * acum
        idx = bisect.bisect_left(cdf, u)
        if idx >= k:
            idx = k - 1
        consultas.append(unicas[idx])
    return consultas


def escribir_documentacion_semillas() -> None:
    """Documenta las semillas y parámetros en scripts/workloads/SEEDS.md."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ruta = OUTPUT_DIR / "SEEDS.md"
    contenido = f"""# Semillas y Parámetros de Workloads

Todos los archivos de operaciones fueron generados con `scripts/generar_workloads.py`
usando semillas fijas para garantizar que las **tres variantes** del benchmark ejecuten
exactamente las mismas operaciones.

| Workload | Archivo | Semilla | Cantidad | Descripción |
| :--- | :--- | :---: | :---: | :--- |
| W1 | `W1_existentes.csv` | `{SEEDS['W1_existentes']}` | {NUM_W1:,} | Claves existentes muestreadas de D2 |
| W2 | `W2_ausentes.csv` | `{SEEDS['W2_ausentes']}` | {NUM_W2:,} | Claves ausentes en el rango `[1..4N]` |
| W3 | `W3_nuevas.csv` | `{SEEDS['W3_nuevas']}` | 10 % de N | Claves nuevas (no presentes en D2) en `[1..4N]` |
| W4 | `W4_rangos.csv` | `{SEEDS['W4_rangos']}` | {NUM_W4:,} | Rangos `[valor_min, valor_max]` de ancho {W4_ANCHO} (~100 resultados) |
| D3 Zipf | `D3_zipf_consultas.csv` | `{SEEDS['D3_zipf']}` | {NUM_D3_QUERIES:,} | Consultas con distribución Zipf (`alpha = {ZIPF_ALPHA}`) sobre D3 |

> Dataset base generado con `scripts/generate_datasets.py` (`SEED = 42`, `ZIPF_PARAMETER = 1.5`).
"""
    ruta.write_text(contenido, encoding="utf-8")


def main() -> None:
    print("=== Generando workloads reproducibles ===")
    escribir_documentacion_semillas()

    for etiqueta, n in SIZES.items():
        print(f"\n--- Tamaño {etiqueta} (N={n:,}) ---")
        out_dir = OUTPUT_DIR / etiqueta

        # --- D2: W1, W2, W3, W4 ---
        ruta_d2 = DATASETS_DIR / f"D2_random_{etiqueta}.csv"
        claves_d2 = leer_claves_csv(ruta_d2)
        if len(claves_d2) != n:
            raise ValueError(f"Se esperaban {n} filas en {ruta_d2}, se leyeron {len(claves_d2)}")
        conjunto_d2 = set(claves_d2)

        w1 = generar_w1(claves_d2, SEEDS["W1_existentes"])
        w2 = generar_w2(conjunto_d2, n, SEEDS["W2_ausentes"])
        w3 = generar_w3(conjunto_d2, n, SEEDS["W3_nuevas"])
        w4 = generar_w4(n, SEEDS["W4_rangos"])

        guardar_csv_columna(out_dir / "W1_existentes.csv", "valor", w1)
        guardar_csv_columna(out_dir / "W2_ausentes.csv", "valor", w2)
        guardar_csv_columna(out_dir / "W3_nuevas.csv", "valor", w3)
        guardar_csv_rangos(out_dir / "W4_rangos.csv", w4)

        # Verificación rápida de densidad de W4 en una muestra
        print(f"  [OK] W1={len(w1):,}, W2={len(w2):,}, W3={len(w3):,}, W4={len(w4):,}")

        # --- D3: Consultas Zipf ---
        ruta_d3 = DATASETS_DIR / f"D3_zipf_{etiqueta}.csv"
        if ruta_d3.exists():
            claves_d3 = leer_claves_csv(ruta_d3)
            d3_q = generar_consultas_zipf_d3(claves_d3, SEEDS["D3_zipf"])
            guardar_csv_columna(out_dir / "D3_zipf_consultas.csv", "valor", d3_q)
            print(f"  [OK] D3_zipf_consultas={len(d3_q):,}")
        else:
            print(f"  [AVISO] No se encontró {ruta_d3}, se omitió D3.")

    print(f"\nListo. Workloads guardados en {OUTPUT_DIR}/ y semillas en {OUTPUT_DIR}/SEEDS.md")


if __name__ == "__main__":
    main()
