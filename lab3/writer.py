import time
import random
from pymongo import MongoClient
from pymongo.write_concern import WriteConcern
from datetime import datetime

# ============ ПОДКЛЮЧЕНИЕ К КЛАСТЕРУ ============

client = MongoClient(
    "mongodb://mongo1:27017,mongo2:27018,mongo3:27019/?replicaSet=rs0",
    serverSelectionTimeoutMS=5000
)

db = client["lab_db"]
collection = db["sensor_data"]

# ============ НАСТРОЙКА WRITE CONCERN ============

# Создаём версию коллекции с подтверждением от большинства
collection_majority = collection.with_options(
    write_concern=WriteConcern(w="majority")
)

# ============ СТАРТ ============

print("=" * 60)
print("MongoDB Replica Set — Continuous Writer")
print("=" * 60)
print("Press Ctrl+C to stop.\n")

count = 0

try:
    while True:
        doc = {
            "sensor_id": random.randint(1, 10),
            "temperature": round(random.uniform(20.0, 30.0), 2),
            "timestamp": datetime.now()
        }

        try:
            # Используем коллекцию с write_concern=majority
            collection_majority.insert_one(doc)
            count += 1
            print(f"[{count}] Inserted: sensor={doc['sensor_id']} | temp={doc['temperature']}°C")

        except Exception as e:
            print(f"[{count}] ERROR: {e}")
            print("Waiting for new primary...")
            time.sleep(2)
            continue

        time.sleep(0.5)

except KeyboardInterrupt:
    print(f"\n{'=' * 60}")
    print(f"Stopped. Total inserts: {count}")
    client.close()
