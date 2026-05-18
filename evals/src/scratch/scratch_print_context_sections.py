import asyncio
import sys
from uuid import UUID

if sys.platform == "win32":
    try:
        if hasattr(asyncio, "WindowsProactorEventLoopPolicy"):
            asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    except Exception:
        pass

from cognee.context_global_variables import set_database_global_context_variables
from cognee.api.v1.search import SearchType
from cognee.modules.search.methods.get_search_type_retriever_instance import get_search_type_retriever_instance

async def check():
    dataset_id = UUID('8e906d43-6b3d-57be-85d7-b3f227db633c')
    principal_id = UUID('1933b72b-d86a-44b5-9e46-2e8894c83db6')
    await set_database_global_context_variables(dataset_id, principal_id)
    
    query = "Do users U000062 and U000152 share a device or IMEI? Cite the supporting usage records."
    
    retriever = await get_search_type_retriever_instance(
        query_type=SearchType.GRAPH_COMPLETION,
        query_text=query,
        top_k=150,
        neighborhood_depth=3,
        neighborhood_seed_top_k=20,
    )
    
    retrieved_objects = await retriever.get_retrieved_objects(query=query)
    context = await retriever.get_context_from_objects(query=query, retrieved_objects=retrieved_objects)

    # Print only the context sections that mention D000537 or U000062 or U000152
    print("\n=== CONTEXT SECTIONS MENTIONING D000537 / U000062 / U000152 ===")
    sections = context.split("\n\n")
    for section in sections:
        s_lower = section.lower()
        if any(x in s_lower for x in ['000537', '000062', '000152', 'hardware', 'device', 'imei']):
            print(section[:500])
            print("---")

if __name__ == "__main__":
    asyncio.run(check())
