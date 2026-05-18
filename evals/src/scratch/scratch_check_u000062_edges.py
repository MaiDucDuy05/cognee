import asyncio
import sys
from uuid import UUID

from cognee.infrastructure.databases.graph import get_graph_engine
from cognee.context_global_variables import set_database_global_context_variables

async def check():
    dataset_id = UUID('8e906d43-6b3d-57be-85d7-b3f227db633c')
    principal_id = UUID('1933b72b-d86a-44b5-9e46-2e8894c83db6')
    await set_database_global_context_variables(dataset_id, principal_id)
    
    graph_engine = await get_graph_engine()
    
    print("\n--- Searching for Nodes containing '000062' ---")
    res1 = await graph_engine.query(
        "MATCH (n:Node) WHERE n.name CONTAINS '000062' OR n.name CONTAINS '00062' OR n.id CONTAINS '000062' RETURN n.id, n.name, n.type"
    )
    for row in res1:
        print(row)
        
    print("\n--- Searching for Nodes containing '000152' ---")
    res2 = await graph_engine.query(
        "MATCH (n:Node) WHERE n.name CONTAINS '000152' OR n.name CONTAINS '00152' OR n.id CONTAINS '000152' RETURN n.id, n.name, n.type"
    )
    for row in res2:
        print(row)
        
    print("\n--- Searching for Nodes containing '000537' ---")
    res3 = await graph_engine.query(
        "MATCH (n:Node) WHERE n.name CONTAINS '000537' OR n.name CONTAINS '00537' OR n.id CONTAINS '000537' RETURN n.id, n.name, n.type"
    )
    for row in res3:
        print(row)

if __name__ == "__main__":
    asyncio.run(check())
