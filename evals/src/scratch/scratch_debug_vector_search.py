import asyncio
import sys
from uuid import UUID

# Ensure Windows Proactor event loop is used
if sys.platform == "win32":
    try:
        if hasattr(asyncio, "WindowsProactorEventLoopPolicy"):
            asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    except Exception:
        pass

from cognee.infrastructure.databases.vector import get_vector_engine
from cognee.context_global_variables import set_database_global_context_variables

async def debug_search():
    dataset_id = UUID('8e906d43-6b3d-57be-85d7-b3f227db633c')
    principal_id = UUID('1933b72b-d86a-44b5-9e46-2e8894c83db6')
    await set_database_global_context_variables(dataset_id, principal_id)
    
    vector_engine = get_vector_engine()
    
    # Query 1
    query1 = "u000062"
    print(f"\nSearching for '{query1}' in Entity_name...")
    res = await vector_engine.search(
        collection_name="Entity_name",
        query_text=query1,
        limit=10,
        include_payload=True
    )
    for r in res:
        print(f"ID: {r.id}, Score: {r.score:.4f}, Payload: {r.payload}")
        
    # Query 2
    query2 = "Do users U000062 and U000152 share a device or IMEI?"
    print(f"\nSearching for '{query2}' in Entity_name...")
    res2 = await vector_engine.search(
        collection_name="Entity_name",
        query_text=query2,
        limit=10,
        include_payload=True
    )
    for r in res2:
        print(f"ID: {r.id}, Score: {r.score:.4f}, Payload: {r.payload}")

if __name__ == "__main__":
    asyncio.run(debug_search())
