import asyncio
from cognee.infrastructure.databases.graph.get_graph_engine import get_graph_engine
import os

async def test():
    # Setup paths matching run_local_test
    os.environ["SKIP_INDEXING"] = "true"
    
    graph_engine = await get_graph_engine()
    
    entities = ["U000062", "U000152"]
    
    query = """
    MATCH (n:Node)-[*1..2]-(m:Node)
    WHERE n.name IN $entities
    RETURN DISTINCT n.name, m.name, m.type
    LIMIT 20
    """
    rows = await graph_engine.query(query, {"entities": entities})
    for row in rows:
        print(row)

if __name__ == "__main__":
    asyncio.run(test())
