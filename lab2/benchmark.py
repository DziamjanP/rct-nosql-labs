import json
import time
import psycopg2
import redis
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import os

# ============ НАСТРОЙКИ ============

POSTGRES_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "user": "postgres",
    "password": "postgres",
    "dbname": "bmw_lab"
}

REDIS_CONFIG = {
    "host": "localhost",
    "port": 6379,
    "decode_responses": True
}

TTL = 3600
SAMPLE_SIZE = 5000

# ============ ФУНКЦИИ ============

def get_car_ids(conn, limit=SAMPLE_SIZE):
    """Получить список ID машин"""
    with conn.cursor() as cur:
        cur.execute(f"SELECT car_id FROM cars LIMIT {limit}")
        return [row[0] for row in cur.fetchall()]

def car_to_dict(data):
    """Преобразовать строку PostgreSQL в словарь"""
    return {
        "car_id": data[0],
        "model": data[1],
        "trim": data[2],
        "year": data[3],
        "price": float(data[4]),
        "color": data[5]
    }

# ============ ТЕСТ 1: ЛЁГКИЙ ЗАПРОС ============

def benchmark_light_without_cache(conn, car_ids):
    """Лёгкий запрос: по car_id (PRIMARY KEY)"""
    start = time.time()
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM cars WHERE car_id = ANY(%s)", (car_ids,))
        cur.fetchall()
    return time.time() - start

def benchmark_light_with_cache(conn, r, car_ids):
    """Лёгкий запрос с кешем"""
    # Прогрев
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM cars WHERE car_id = ANY(%s)", (car_ids,))
        rows = cur.fetchall()
    
    pipe = r.pipeline()
    for row in rows:
        pipe.setex(f"car:{row[0]}", TTL, json.dumps(car_to_dict(row)))
    pipe.execute()
    
    # Замер
    start = time.time()
    pipe = r.pipeline()
    for cid in car_ids:
        pipe.get(f"car:{cid}")
    pipe.execute()
    return time.time() - start

# ============ ТЕСТ 2: ТЯЖЁЛЫЙ ЗАПРОС ============

def benchmark_heavy_without_cache(conn, model="X5"):
    """Тяжёлый запрос: поиск по model БЕЗ индекса (Full Scan)"""
    start = time.time()
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM cars WHERE model = %s", (model,))
        rows = cur.fetchall()
    return time.time() - start, len(rows)

def benchmark_heavy_with_cache(conn, r, model="X5"):
    """Тяжёлый запрос с кешем"""
    # Первый раз — из PostgreSQL (и кешируем)
    start = time.time()
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM cars WHERE model = %s", (model,))
        rows = cur.fetchall()
    time_first = time.time() - start
    
    # Кешируем результат
    cache_key = f"query:model:{model}"
    r.setex(cache_key, TTL, json.dumps([car_to_dict(row) for row in rows]))
    
    # Второй раз — из Redis
    start = time.time()
    r.get(cache_key)
    time_cached = time.time() - start
    
    return time_first, time_cached

# ============ MAIN ============

def main():
    print("=== Redis Cache Lab: BMW Dealership ===\n")
    
    print("1. Connecting to databases...")
    conn = psycopg2.connect(**POSTGRES_CONFIG)
    r = redis.Redis(**REDIS_CONFIG)
    r.ping()
    print("   PostgreSQL: OK")
    print("   Redis: OK")
    
    car_ids = get_car_ids(conn, limit=SAMPLE_SIZE)
    print(f"\n2. Loaded {len(car_ids)} car IDs for testing")
    
    results = {}
    
    # ============ ТЕСТ 1: ЛЁГКИЙ ============
    print("\n" + "="*50)
    print("ТЕСТ 1: ЛЁГКИЙ ЗАПРОС (по car_id, PRIMARY KEY)")
    print("="*50)
    
    r.flushall()
    print("\n3.1. WITHOUT cache...")
    time_light_without = benchmark_light_without_cache(conn, car_ids)
    print(f"     {time_light_without*1000/len(car_ids):.3f} ms/request")
    
    print("\n3.2. WITH cache...")
    time_light_with = benchmark_light_with_cache(conn, r, car_ids)
    print(f"     {time_light_with*1000/len(car_ids):.3f} ms/request")
    
    light_speedup = time_light_without / time_light_with
    print(f"\n     Speedup: {light_speedup:.2f}x")
    
    results["light"] = {
        "without_cache_ms": time_light_without*1000/len(car_ids),
        "with_cache_ms": time_light_with*1000/len(car_ids),
        "speedup": light_speedup
    }
    
    # ============ ТЕСТ 2: ТЯЖЁЛЫЙ ============
    print("\n" + "="*50)
    print("ТЕСТ 2: ТЯЖЁЛЫЙ ЗАПРОС (по model, Full Scan)")
    print("="*50)
    
    r.flushall()
    print("\n4.1. WITHOUT cache...")
    time_heavy_without, count = benchmark_heavy_without_cache(conn, "X5")
    print(f"     {time_heavy_without*1000:.3f} ms (найдено {count} машин)")
    
    print("\n4.2. WITH cache...")
    time_heavy_first, time_heavy_cached = benchmark_heavy_with_cache(conn, r, "X5")
    print(f"     Первый раз (PostgreSQL): {time_heavy_first*1000:.3f} ms")
    print(f"     Второй раз (Redis):      {time_heavy_cached*1000:.3f} ms")
    
    heavy_speedup = time_heavy_first / time_heavy_cached
    print(f"\n     Speedup: {heavy_speedup:.2f}x")
    
    results["heavy"] = {
        "without_cache_ms": time_heavy_first*1000,
        "with_cache_ms": time_heavy_cached*1000,
        "speedup": heavy_speedup,
        "rows": count
    }
    
    # ============ СОХРАНЕНИЕ ============
    os.makedirs("results", exist_ok=True)
    with open("results/benchmark_results.json", "w") as f:
        json.dump(results, f, indent=2)
    
    # ============ ГРАФИК ============
    print("\n6. Generating charts...")
    
    # График 1: Сравнение по тестам
    fig, ax = plt.subplots(figsize=(12, 6))
    
    test_names = ["Лёгкий\n(car_id)", "Тяжёлый\n(model)"]
    without_times = [
        results["light"]["without_cache_ms"],
        results["heavy"]["without_cache_ms"]
    ]
    with_times = [
        results["light"]["with_cache_ms"],
        results["heavy"]["with_cache_ms"]
    ]
    
    x = range(len(test_names))
    width = 0.35
    
    bars1 = ax.bar([i - width/2 for i in x], without_times, width, label="PostgreSQL", color="#e74c3c")
    bars2 = ax.bar([i + width/2 for i in x], with_times, width, label="Redis", color="#2ecc71")
    
    ax.set_ylabel("Time (ms)")
    ax.set_title("Redis Cache Performance — BMW Dealership")
    ax.set_xticks(x)
    ax.set_xticklabels(test_names)
    ax.legend()
    ax.set_yscale("log")
    
    for bars in [bars1, bars2]:
        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2, height,
                    f"{height:.3f}", ha="center", va="bottom", fontsize=9)
    
    plt.tight_layout()
    plt.savefig("results/cache_performance.png", dpi=150)
    plt.close()
    print("   Chart saved: results/cache_performance.png")
    
    # График 2: Speedup
    fig, ax = plt.subplots(figsize=(10, 6))
    
    speedups = [
        results["light"]["speedup"],
        results["heavy"]["speedup"]
    ]
    colors = ["#f39c12", "#3498db"]
    
    bars = ax.bar(test_names, speedups, color=colors)
    ax.set_ylabel("Speedup (x times)")
    ax.set_title("Redis Speedup by Query Type")
    
    for bar, s in zip(bars, speedups):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height(),
                f"{s:.1f}x", ha="center", va="bottom", fontsize=14, fontweight="bold")
    
    plt.tight_layout()
    plt.savefig("results/speedup_comparison.png", dpi=150)
    plt.close()
    print("   Chart saved: results/speedup_comparison.png")
    
    # ============ ИТОГ ============
    print("\n" + "="*50)
    print("=== FINAL RESULTS ===")
    print("="*50)
    
    print(f"\n1. ЛЁГКИЙ ЗАПРОС (car_id):")
    print(f"   PostgreSQL: {results['light']['without_cache_ms']:.3f} ms/request")
    print(f"   Redis:      {results['light']['with_cache_ms']:.3f} ms/request")
    print(f"   Speedup:    {results['light']['speedup']:.2f}x")
    
    print(f"\n2. ТЯЖЁЛЫЙ ЗАПРОС (model = 'X5'):")
    print(f"   PostgreSQL: {results['heavy']['without_cache_ms']:.3f} ms")
    print(f"   Redis:      {results['heavy']['with_cache_ms']:.3f} ms")
    print(f"   Speedup:    {results['heavy']['speedup']:.2f}x")
    print(f"   Найдено:    {results['heavy']['rows']} машин")
    
    conn.close()
    r.close()

if __name__ == "__main__":
    main()
