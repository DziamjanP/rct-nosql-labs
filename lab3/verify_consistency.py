from pymongo import MongoClient

NODES = [
    ("mongo1", "mongo1:27017"),
    ("mongo2", "mongo2:27018"),
    ("mongo3", "mongo3:27019"),
]

print("=" * 60)
print("MongoDB Replica Set — Consistency Check")
print("=" * 60)

counts = {}

for name, host in NODES:
    try:
        client = MongoClient(
            f"mongodb://{host}/?directConnection=true",
            serverSelectionTimeoutMS=5000,
            readPreference="secondaryPreferred"
        )
        
        count = client["lab_db"]["sensor_data"].count_documents({})
        counts[name] = count
        print(f"  {name:<10} | {host:<20} | documents: {count}")
        client.close()

    except Exception as e:
        counts[name] = None
        print(f"  {name:<10} | {host:<20} | ERROR: {e}")

print("\n" + "=" * 60)

valid_counts = [c for c in counts.values() if c is not None]

if len(valid_counts) == 0:
    print("No nodes reachable!")
elif len(set(valid_counts)) == 1:
    print(f"CONSISTENT: All nodes have {valid_counts[0]} documents.")
elif max(valid_counts) - min(valid_counts) <= 2:
    print(f"ALMOST CONSISTENT: Diff = {max(valid_counts) - min(valid_counts)} documents.")
    print("(This is normal during active writes.)")
else:
    print(f"INCONSISTENT: Difference = {max(valid_counts) - min(valid_counts)} documents.")
    print("Wait for replication to complete and try again.")

print("=" * 60)
