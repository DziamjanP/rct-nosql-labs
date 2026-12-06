import json
import psycopg2
from psycopg2.extras import execute_values

def load_data(data_dir="data"):
    with open(f"{data_dir}/cars.json") as f:
        return json.load(f)

def create_table(conn):
    """Создание таблицы cars (без дополнительных индексов)"""
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS cars (
                car_id TEXT PRIMARY KEY,
                model TEXT,
                trim TEXT,
                year INTEGER,
                price NUMERIC,
                color TEXT,
                engine TEXT,
                is_available BOOLEAN
            )
        """)
        conn.commit()
        print("Table created")

def load_cars(conn, cars):
    """Загрузка машин в PostgreSQL"""
    with conn.cursor() as cur:
        cur.execute("TRUNCATE cars")
        
        values = [
            (
                c["car_id"],
                c["model"],
                c["trim"],
                c["year"],
                c["price"],
                c["color"],
                c["engine"],
                c["is_available"]
            ) for c in cars
        ]
        
        execute_values(
            cur,
            "INSERT INTO cars (car_id, model, trim, year, price, color, engine, is_available) VALUES %s",
            values,
            page_size=1000
        )
        conn.commit()
        print(f"Loaded {len(cars)} cars")

if __name__ == "__main__":
    conn = psycopg2.connect(
        host="localhost",
        port=5432,
        user="postgres",
        password="postgres",
        dbname="bmw_lab"
    )
    
    cars = load_data()
    create_table(conn)
    load_cars(conn, cars)
    
    conn.close()
    print("Data loading complete!")
