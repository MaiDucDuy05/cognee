import asyncio
import sys
from uuid import UUID
from cognee.infrastructure.databases.graph import get_graph_engine
from cognee.context_global_variables import set_database_global_context_variables

async def dump():
    dataset_id = UUID('8e906d43-6b3d-57be-85d7-b3f227db633c')
    principal_id = UUID('1933b72b-d86a-44b5-9e46-2e8894c83db6')
    await set_database_global_context_variables(dataset_id, principal_id)
    
    graph_engine = await get_graph_engine()
    
    print("=== Search for nodes containing '704' or '480' ===")
    res = await graph_engine.query(
        "MATCH (n:Node) WHERE n.name CONTAINS '704' OR n.name CONTAINS '480' RETURN n.name, n.type, n.id LIMIT 20"
    )
    for row in res:
        print(row)
        
    print("\n=== Search for relationships between +15550000704 and +15550000480 ===")
    res2 = await graph_engine.query("""
        MATCH (a:Node)-[r1]-(c:Node)-[r2]-(b:Node)
        WHERE (a.name CONTAINS '704' OR a.name CONTAINS '204')
          AND (b.name CONTAINS '480')
        RETURN a.name, r1.relationship_name, c.name, c.type, r2.relationship_name, b.name
        LIMIT 10
    """)
    for row in res2:
        print(row)

if __name__ == "__main__":
    asyncio.run(dump())
