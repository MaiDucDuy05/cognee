"""
The REAL issue found:

DocumentChunk 9f49859e (D000537 doc for U000152) IS in the seed list (from vector search hits).
But the neighborhood query with 150 seeds is returning None (NoneType is not iterable).

The Kuzu adapter's get_neighborhood() fails with large node_ids list (150 nodes), causing:
'NoneType' object is not iterable at line: neighbor_ids = [row[0] for row in neighbor_rows if row[0]]

This means Kuzu's parameterized IN $node_ids query crashes/returns None with 150 items.

WORKAROUND: Instead of using neighborhood traversal, we can search DocumentChunk_text
directly for device-related content and use a DIRECT KuzuDB query to get the D000537 subgraph.

ACTUAL FIX: The D000537 DocumentChunk (9f49859e) IS a seed node in the vector search results!
Check earlier debug: the vector search for "Do users U000062 and U000152 share a device..."
returned '9f49859e' as a seed (its text mentions D000537).

So the fix is: make sure 9f49859e is indexed in LanceDB AND that the neighborhood query
doesn't crash with large seed lists.

Let's verify: is 9f49859e indexed in LanceDB Entity_name or DocumentChunk_text?
"""
import asyncio
from uuid import UUID
from cognee.infrastructure.databases.vector import get_vector_engine
from cognee.infrastructure.databases.graph import get_graph_engine
from cognee.context_global_variables import set_database_global_context_variables

async def check():
    dataset_id = UUID('8e906d43-6b3d-57be-85d7-b3f227db633c')
    principal_id = UUID('1933b72b-d86a-44b5-9e46-2e8894c83db6')
    await set_database_global_context_variables(dataset_id, principal_id)
    
    graph_engine = await get_graph_engine()
    vector_engine = get_vector_engine()
    
    # The critical question: what seed node IDs does the vector search actually return
    # for the Q1 query? We see 9f49859e appears in the seed list from the run logs.
    # But the neighborhood query crashes with NoneType.
    
    # Let's test: do a small neighborhood query with just 2 seeds to see if d000537 appears
    print("=== Test get_neighborhood with small seed list (just 2 relevant nodes) ===")
    # Seed 1: e4b4dd9f = D000537 doc for U000062
    # Seed 2: 9f49859e = D000537 doc for U000152
    seed_ids = [
        'e4b4dd9f-9a1c-59f4-a5ef-48fd5adb7944',
        '9f49859e-1ae7-580d-ae4d-24cc0a79c86f',
    ]
    nodes_data, edges_data = await graph_engine.get_neighborhood(seed_ids, depth=2)
    print(f"  Found {len(nodes_data)} nodes and {len(edges_data)} edges")
    print("  Nodes with 'd000537' or 'U000062' or 'U000152':")
    for node_id, props in nodes_data:
        name = props.get('name', '')
        if any(x in name.lower() for x in ['000062', '000152', 'd000537']):
            print(f"    {name} ({props.get('type', '')})")
    
    print("\n=== Now test: is 'user with phone number +15550000062' (756b3330) INDEXED in LanceDB? ===")
    res = await vector_engine.search(
        collection_name="Entity_name",
        query_text="user with phone number +15550000062",
        limit=5,
        include_payload=True
    )
    for r in res:
        print(f"  Score: {r.score:.4f}, id: {r.id}, text: {r.payload.get('text', '')}")
    
    print("\n=== Is the DocChunk 9f49859e indexed in DocumentChunk_text? ===")
    res2 = await vector_engine.search(
        collection_name="DocumentChunk_text",
        query_text="U000152 D000537 hardware device",
        limit=5,
        include_payload=True
    )
    for r in res2:
        print(f"  Score: {r.score:.4f}, id: {r.id}")
        print(f"    text: {str(r.payload.get('text', ''))[:100]}")

if __name__ == "__main__":
    asyncio.run(check())
