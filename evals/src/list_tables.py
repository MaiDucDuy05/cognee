import sqlite3
import os

db_path = r'E:\project\GraphRAG\cognee-project\cognee\cognee\.cognee_system\databases\cognee_db'

if not os.path.exists(db_path):
    print(f"DB not found at {db_path}")
    exit(1)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
tables = cursor.fetchall()
for table in tables:
    print(table[0])

conn.close()
