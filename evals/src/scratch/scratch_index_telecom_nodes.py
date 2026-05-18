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
from cognee.infrastructure.databases.vector import get_vector_engine
from cognee.modules.engine.models.Entity import Entity
from cognee.context_global_variables import set_database_global_context_variables

async def run_indexing():
    dataset_id = UUID('8e906d43-6b3d-57be-85d7-b3f227db633c')
    principal_id = UUID('1933b72b-d86a-44b5-9e46-2e8894c83db6')
    await set_database_global_context_variables(dataset_id, principal_id)
    
    graph_engine = await get_graph_engine()
    vector_engine = get_vector_engine()
    
    print("Fetching all nodes from KuzuDB...")
    res = await graph_engine.query("MATCH (n:Node) RETURN n.id, n.name, n.type")
    
    entities = []
    for row in res:
        node_id_str, node_name, node_type = row
        try:
            node_uuid = UUID(node_id_str)
        except Exception:
            # Fallback if id is not a valid UUID string
            import uuid
            node_uuid = uuid.uuid5(uuid.NAMESPACE_OID, node_id_str)
            
        entity = Entity(
            id = node_uuid,
            name = node_name,
            description = node_type or "",
        )
        entities.append(entity)
        
    print(f"Loaded {len(entities)} nodes from KuzuDB.")
    print("Indexing nodes in LanceDB (Entity_name)...")
    
    # Let's index them in batches of 100
    batch_size = 100
    for i in range(0, len(entities), batch_size):
        batch = entities[i:i+batch_size]
        print(f"Indexing batch {i // batch_size + 1} / {len(entities) // batch_size + 1}...")
        await vector_engine.index_data_points("Entity", "name", batch)
        
    print("Indexing completed successfully!")

if __name__ == "__main__":
    asyncio.run(run_indexing())
