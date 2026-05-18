"""
Confirm the exact 4-hop path from u000062 to D000537:
u000062 -> 15550000062 (phone Entity) -> DocumentChunk (e4b4dd9f) -> d000537

Step 1: u000062 -[registered_phone_number]-> 15550000062 (Entity, id=277efb6e)
Step 2: 15550000062 <- DocumentChunk -[contains]-> d000537 (back-edge from DocumentChunk e4b4dd9f)

The path is: u000062 -> 15550000062 -> [via DocumentChunk] -> d000537 = 4 hops total.
neighborhood_depth=3 is NOT enough. Must be 4.
"""
import asyncio
import sys
from uuid import UUID

from cognee.infrastructure.databases.graph import get_graph_engine
from cognee.context_global_variables import set_database_global_context_variables

async def confirm_path():
    dataset_id = UUID('8e906d43-6b3d-57be-85d7-b3f227db633c')
    principal_id = UUID('1933b72b-d86a-44b5-9e46-2e8894c83db6')
    await set_database_global_context_variables(dataset_id, principal_id)
    
    graph_engine = await get_graph_engine()
    
    print("=== Step 1: neighbors of phone Entity '15550000062' (id=277efb6e) ===")
    res = await graph_engine.query("""
        MATCH (phone:Node)-[r]->(n:Node)
        WHERE phone.id = '277efb6e-f49a-5131-b698-f07757c4809e'
        RETURN r.relationship_name, n.name, n.type, n.id
    """)
    for row in res:
        print(f"  {row}")

    print("\n=== Step 1b: Who points TO phone Entity '15550000062' (incoming edges) ===")
    res2 = await graph_engine.query("""
        MATCH (n:Node)-[r]->(phone:Node)
        WHERE phone.id = '277efb6e-f49a-5131-b698-f07757c4809e'
        RETURN n.name, n.type, n.id, r.relationship_name
    """)
    for row in res2:
        print(f"  {row}")

    print("\n=== Step 2: neighbors of DocumentChunk 'e4b4dd9f' (D000537 doc) ===")
    res3 = await graph_engine.query("""
        MATCH (doc:Node)-[r]->(n:Node)
        WHERE doc.id = 'e4b4dd9f-9a1c-59f4-a5ef-48fd5adb7944'
        RETURN r.relationship_name, n.name, n.type, n.id
    """)
    for row in res3:
        print(f"  {row}")
        
    print("\n=== Explicit 4-hop path from u000062 to d000537 ===")
    res4 = await graph_engine.query("""
        MATCH p = (start:Node)-[*4]->(d:Node)
        WHERE start.id = '2ae3f45f-4582-557e-b2f1-0ff26dec2e89'
          AND d.id = '01bcf4d4-544a-5eb7-80bc-77187bf26b41'
        RETURN [n in nodes(p) | n.name][0..5]
        LIMIT 3
    """)
    print(f"  Paths: {res4}")

if __name__ == "__main__":
    asyncio.run(confirm_path())
