from pymongo import MongoClient

client = MongoClient(
    "mongodb://mongo1:27017,mongo2:27018,mongo3:27019/?replicaSet=rs0",
    serverSelectionTimeoutMS=5000
)

print("=" * 60)
print("MongoDB Replica Set — Status")
print("=" * 60)

try:
    status = client.admin.command("replSetGetStatus")
    
    print(f"Set name: {status['set']}")
    print(f"Members: {len(status['members'])}\n")
    
    for member in status["members"]:
        state = member["stateStr"]
        name = member["name"]
        health = "healthy" if member["health"] == 1 else "unhealthy"
        
        print(f"  {name:<20} | {state:<12} | {health}")
    
    print("\n" + "=" * 60)
    
    primary = [m for m in status["members"] if m["stateStr"] == "PRIMARY"]
    if primary:
        print(f"Current PRIMARY: {primary[0]['name']}")
    else:
        print("WARNING: No PRIMARY found!")

except Exception as e:
    print(f"ERROR: {e}")

finally:
    client.close()
