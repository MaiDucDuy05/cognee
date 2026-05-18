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

from cognee.modules.retrieval.graph_completion_retriever import GraphCompletionRetriever
from cognee.context_global_variables import set_database_global_context_variables
from cognee.api.v1.search import SearchType
from cognee.modules.search.methods.get_search_type_retriever_instance import get_search_type_retriever_instance

async def check_retrieval():
    dataset_id = UUID('8e906d43-6b3d-57be-85d7-b3f227db633c')
    principal_id = UUID('1933b72b-d86a-44b5-9e46-2e8894c83db6')
    await set_database_global_context_variables(dataset_id, principal_id)
    
    query = "Do users U000062 and U000152 share a device or IMEI? Cite the supporting usage records."
    
    retriever = await get_search_type_retriever_instance(
        query_type = SearchType.GRAPH_COMPLETION,
        query_text = query,
        top_k = 100,
        neighborhood_depth = 3,
        neighborhood_seed_top_k = 100,
    )
    
    retrieved_objects = await retriever.get_retrieved_objects(query = query)
    
    print("\n--- Listing edges matching U000062, U000152, or D000537 ---")
    for edge in retrieved_objects:
        e_str = str(edge).lower()
        if "000062" in e_str or "000152" in e_str or "000537" in e_str or "d000537" in e_str:
            print(edge)

if __name__ == "__main__":
    asyncio.run(check_retrieval())
