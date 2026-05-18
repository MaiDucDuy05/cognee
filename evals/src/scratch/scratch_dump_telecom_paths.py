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
    
    print("=== Neighbors of u000062 (2ae3f45f) ===")
    res = await graph_engine.query(
        "MATCH (u:Node)-[r]-(n:Node) WHERE u.id = '2ae3f45f-4582-557e-b2f1-0ff26dec2e89' RETURN u.name, r.relationship_name, n.name, n.type, n.id"
    )
    for row in res:
        print(row)
        
    print("\n=== Neighbors of user u000152 (d8ab461e) ===")
    res = await graph_engine.query(
        "MATCH (u:Node)-[r]-(n:Node) WHERE u.id = 'd8ab461e-e3d9-5524-8256-89f9b374809f' RETURN u.name, r.relationship_name, n.name, n.type, n.id"
    )
    for row in res:
        print(row)

    print("\n=== Neighbors of d000537 (01bcf4d4) ===")
    res = await graph_engine.query(
        "MATCH (u:Node)-[r]-(n:Node) WHERE u.id = '01bcf4d4-544a-5eb7-80bc-77187bf26b41' RETURN u.name, r.relationship_name, n.name, n.type, n.id"
    )
    for row in res:
        print(row)

if __name__ == "__main__":
    asyncio.run(dump())
