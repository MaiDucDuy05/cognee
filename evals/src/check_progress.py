import sqlite3
import os

db_path = r'E:\project\GraphRAG\cognee-project\cognee\cognee\.cognee_system\databases\cognee_db'

if not os.path.exists(db_path):
    print(f"DB not found at {db_path}")
    exit(1)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

try:
    cursor.execute("SELECT count(*) FROM nodes")
    nodes = cursor.fetchone()[0]
    cursor.execute("SELECT count(*) FROM edges")
    edges = cursor.fetchone()[0]
    
    # Try to count processed dataset_data to track progress
    try:
        cursor.execute("SELECT count(*) FROM dataset_data")
        docs = cursor.fetchone()[0]
    except:
        docs = "Unknown"
        
    print(f"Graph progress: {nodes} nodes, {edges} edges")
    print(f"Processed: {docs} / 2652 documents")
except Exception as e:
    print(f"Error: {e}")
finally:
    conn.close()
