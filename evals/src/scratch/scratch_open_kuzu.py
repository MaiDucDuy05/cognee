import asyncio
import os
import sys

# Direct Kuzu access
KUZU_DB_PATH = r"E:\project\GraphRAG\cognee-project\cognee\cognee\.cognee_system\databases\1933b72b-d86a-44b5-9e46-2e8894c83db6\8e906d43-6b3d-57be-85d7-b3f227db633c.pkl"

async def test_kuzu():
    import kuzu
    print(f"Kuzu version: {kuzu.__version__}")
    
    try:
        # Try without read_only
        db = kuzu.Database(KUZU_DB_PATH)
        conn = kuzu.Connection(db)
        print("Successfully opened Kuzu database!")
        
        # Test query
        res = conn.execute("MATCH (n) RETURN count(n)")
        if res.has_next():
            print(f"Node count: {res.get_next()[0]}")
            
        res = conn.execute("MATCH ()-[r]->() RETURN count(r)")
        if res.has_next():
            print(f"Edge count: {res.get_next()[0]}")
            
        # Sample Node Types
        res = conn.execute("MATCH (n:Node) RETURN n.type, count(n)")
        print("\nNode Types:")
        while res.has_next():
            print(f"  {res.get_next()}")
            
        # Let's check user names
        res = conn.execute("MATCH (n:Node) WHERE n.name CONTAINS 'U000342' OR n.name CONTAINS 'U000293' RETURN n.id, n.name, n.type")
        print("\nTarget Users:")
        while res.has_next():
            print(f"  {res.get_next()}")
            
        db.close()
    except Exception as e:
        print(f"Error opening Kuzu: {e}")

if __name__ == "__main__":
    asyncio.run(test_kuzu())
