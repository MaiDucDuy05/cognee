import sqlite3
import os
import json

db_path = r"E:\project\GraphRAG\cognee-project\cognee\cognee\.cognee_system\databases\cognee_db"

def check_datasets():
    print(f"Relational SQLite DB Path: {db_path}")
    print(f"Exists: {os.path.exists(db_path)}")
    
    if not os.path.exists(db_path):
        return
        
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Check tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [r[0] for r in cursor.fetchall()]
    print(f"Tables: {tables}")
    
    # Inspect users
    if "users" in tables:
        print("\n--- Users ---")
        cursor.execute("SELECT id, email FROM users")
        for r in cursor.fetchall():
            print(f"  User ID: {r[0]}, Email: {r[1]}")
            
    # Inspect datasets
    if "datasets" in tables:
        print("\n--- Datasets ---")
        cursor.execute("SELECT id, name, owner_id FROM datasets")
        for r in cursor.fetchall():
            print(f"  Dataset ID: {r[0]}, Name: {r[1]}, Owner: {r[2]}")
            
    # Inspect dataset_databases
    if "dataset_databases" in tables:
        print("\n--- Dataset Databases ---")
        cursor.execute("SELECT id, name, dataset_id, owner_id, graph_database_name, graph_database_provider, graph_database_connection_info FROM dataset_databases")
        for r in cursor.fetchall():
            print(f"  DB ID: {r[0]}")
            print(f"    Name: {r[1]}")
            print(f"    Dataset ID: {r[2]}")
            print(f"    Owner: {r[3]}")
            print(f"    Graph DB Name: {r[4]}")
            print(f"    Provider: {r[5]}")
            print(f"    Connection Info: {r[6][:200] if r[6] else ''}")
            
    # Inspect any other tables like nodes/edges
    if "nodes" in tables:
        cursor.execute("SELECT count(*) FROM nodes")
        print(f"\nNodes count: {cursor.fetchone()[0]}")
        
    if "edges" in tables:
        cursor.execute("SELECT count(*) FROM edges")
        print(f"Edges count: {cursor.fetchone()[0]}")
        
    conn.close()

if __name__ == "__main__":
    check_datasets()
