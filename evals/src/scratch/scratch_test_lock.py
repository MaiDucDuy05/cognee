import asyncio
import sys
from uuid import UUID

from cognee.infrastructure.databases.graph import get_graph_engine
from cognee.infrastructure.databases.vector import get_vector_engine
from cognee.context_global_variables import set_database_global_context_variables

async def run_test():
    print("STEP 1: Setting context variables...")
    sys.stdout.flush()
    dataset_id = UUID('8e906d43-6b3d-57be-85d7-b3f227db633c')
    principal_id = UUID('1933b72b-d86a-44b5-9e46-2e8894c83db6')
    await set_database_global_context_variables(dataset_id, principal_id)
    
    print("STEP 2: Getting graph engine...")
    sys.stdout.flush()
    graph_engine = await get_graph_engine()
    print("STEP 2 DONE. graph_engine is:", graph_engine)
    sys.stdout.flush()
    
    print("STEP 3: Getting vector engine...")
    sys.stdout.flush()
    vector_engine = get_vector_engine()
    print("STEP 3 DONE. vector_engine is:", vector_engine)
    sys.stdout.flush()
    
    print("STEP 4: Querying KuzuDB...")
    sys.stdout.flush()
    res = await graph_engine.query("MATCH (n:Node) RETURN count(n)")
    print("STEP 4 DONE. count:", res[0][0])
    sys.stdout.flush()

if __name__ == "__main__":
    asyncio.run(run_test())
