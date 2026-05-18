import asyncio
import os
import sys
from uuid import UUID

# Ensure Windows Proactor event loop is used
if sys.platform == "win32":
    try:
        if hasattr(asyncio, "WindowsProactorEventLoopPolicy"):
            asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    except Exception:
        pass

from cognee.infrastructure.databases.graph import get_graph_engine
from cognee.context_global_variables import set_database_global_context_variables

async def run_check():
    dataset_id = UUID('8e906d43-6b3d-57be-85d7-b3f227db633c')
    principal_id = UUID('1933b72b-d86a-44b5-9e46-2e8894c83db6')
    await set_database_global_context_variables(dataset_id, principal_id)
    
    graph_engine = await get_graph_engine()
    
    print("\n--- 1. Checking Nodes for U000062 and U000152 ---")
    res = await graph_engine.query(
        "MATCH (n:Node) WHERE n.name CONTAINS 'u000062' OR n.name CONTAINS 'u000152' OR n.name CONTAINS 'U000062' OR n.name CONTAINS 'U000152' RETURN n.id, n.name, n.type"
    )
    for row in res:
        print(f"Node: {row}")
        
    print("\n--- 2. Checking Connections of U000062's Phone ---")
    # Phone numbers for U000062 and U000152 are usually 15550000062 and 15550000152
    res2 = await graph_engine.query(
        "MATCH (n:Node)-[r:EDGE]->(m:Node) WHERE n.name CONTAINS '15550000062' OR m.name CONTAINS '15550000062' RETURN n.name, n.type, r.relationship_name, m.name, m.type"
    )
    for row in res2:
        print(f"Edge: {row[0]} ({row[1]}) --[{row[2]}]--> {row[3]} ({row[4]})")
        
    print("\n--- 3. Checking Connections of U000152's Phone ---")
    res3 = await graph_engine.query(
        "MATCH (n:Node)-[r:EDGE]->(m:Node) WHERE n.name CONTAINS '15550000152' OR m.name CONTAINS '15550000152' RETURN n.name, n.type, r.relationship_name, m.name, m.type"
    )
    for row in res3:
        print(f"Edge: {row[0]} ({row[1]}) --[{row[2]}]--> {row[3]} ({row[4]})")

    print("\n--- 4. Checking Paths between U000062 and U000152 up to 4 hops ---")
    res4 = await graph_engine.query(
        "MATCH p = (a:Node)-[r:EDGE*1..4]-(b:Node) WHERE (a.name CONTAINS 'u000062' OR a.name CONTAINS 'U000062') AND (b.name CONTAINS 'u000152' OR b.name CONTAINS 'U000152') RETURN [n.name for n in nodes(p)], [rel.relationship_name for rel in relationships(p)]"
    )
    for row in res4:
        print(f"Path: {row[0]} along relations {row[1]}")

if __name__ == "__main__":
    asyncio.run(run_check())
