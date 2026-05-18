import asyncio
import sys
from uuid import UUID

from cognee.infrastructure.databases.graph import get_graph_engine
from cognee.context_global_variables import set_database_global_context_variables

async def trace_graph_paths():
    dataset_id = UUID('8e906d43-6b3d-57be-85d7-b3f227db633c')
    principal_id = UUID('1933b72b-d86a-44b5-9e46-2e8894c83db6')
    await set_database_global_context_variables(dataset_id, principal_id)
    
    graph_engine = await get_graph_engine()
    
    # Node IDs from earlier debug:
    # 'u000062' = 2ae3f45f-4582-557e-b2f1-0ff26dec2e89
    # 'user with phone number +15550000062' = 756b3330-2a33-546e-b44f-9ccbe41e878c
    # 'd000537' = 01bcf4d4-544a-5eb7-80bc-77187bf26b41
    
    print("=== Check 1-hop from 'u000062' ===")
    res2 = await graph_engine.query("""
        MATCH (start:Node)-[r]->(n:Node)
        WHERE start.id = '2ae3f45f-4582-557e-b2f1-0ff26dec2e89'
        RETURN r.relationship_name, n.name, n.type
    """)
    for row in res2:
        print(f"  {row}")
    
    print("\n=== Check 1-hop from 'user with phone number +15550000062' -> d000537 ===")
    res3 = await graph_engine.query("""
        MATCH (start:Node)-[r]->(d:Node)
        WHERE start.id = '756b3330-2a33-546e-b44f-9ccbe41e878c'
        RETURN r.relationship_name, d.name, d.type
    """)
    for row in res3:
        print(f"  {row}")
    
    print("\n=== Check if any path exists u000062 <--> user with phone number +15550000062 ===")
    # Check shared neighbors (2-hop)
    res4 = await graph_engine.query("""
        MATCH (a:Node)-[r1]->(mid:Node)
        WHERE a.id = '2ae3f45f-4582-557e-b2f1-0ff26dec2e89'
        RETURN mid.name, mid.type, mid.id
        LIMIT 20
    """)
    print("  1-hop neighbors of u000062:")
    for row in res4:
        print(f"    {row}")
        
    print("\n=== Check if DocumentChunk e4b4dd9f (D000537 doc) is reachable from u000062 via 3 hops ===")
    res5 = await graph_engine.query("""
        MATCH p = (start:Node)-[*1..4]-(d:Node)
        WHERE start.id = '2ae3f45f-4582-557e-b2f1-0ff26dec2e89'
          AND d.id = 'e4b4dd9f-9a1c-59f4-a5ef-48fd5adb7944'
        RETURN length(p)
        LIMIT 5
    """)
    print(f"  Path lengths from u000062 to D000537 DocumentChunk: {res5}")

if __name__ == "__main__":
    asyncio.run(trace_graph_paths())
