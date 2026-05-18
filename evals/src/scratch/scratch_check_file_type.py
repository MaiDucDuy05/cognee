import pickle
import sqlite3
import os

file_path = r"E:\project\GraphRAG\cognee-project\cognee\cognee\.cognee_system\databases\1933b72b-d86a-44b5-9e46-2e8894c83db6\8e906d43-6b3d-57be-85d7-b3f227db633c.pkl"

def check_file():
    print(f"File: {file_path}")
    print(f"Size: {os.path.getsize(file_path)} bytes")
    
    with open(file_path, "rb") as f:
        header = f.read(100)
        print(f"First 100 bytes: {header}")
        
    # Check SQLite
    if header.startswith(b"SQLite format 3"):
        print("-> It's a SQLite database!")
        conn = sqlite3.connect(file_path)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        print(f"Tables: {cursor.fetchall()}")
        conn.close()
        return

    # Try Pickle
    try:
        with open(file_path, "rb") as f:
            data = pickle.load(f)
            print(f"-> Successfully loaded as pickle!")
            print(f"Data type: {type(data)}")
            if isinstance(data, dict):
                print(f"Keys: {list(data.keys())[:20]}")
            elif hasattr(data, "__dict__"):
                print(f"Object class: {data.__class__.__name__}")
                print(f"Attributes: {list(data.__dict__.keys())[:20]}")
            else:
                print(f"Representation: {str(data)[:200]}")
    except Exception as e:
        print(f"Pickle load error: {e}")

if __name__ == "__main__":
    check_file()
