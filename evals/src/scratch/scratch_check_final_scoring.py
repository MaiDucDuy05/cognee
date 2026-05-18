"""
FINAL DIAGNOSIS:
- Neighborhood retrieval with 20 seeds, depth=3: 4270 nodes and 12481 edges -- success!
- Top-150 triplets resolved for LLM: 147 nodes, 150 connections
- But LLM says "no evidence of shared device"

THEREFORE: The D000537 node IS in the 4270-node subgraph, but its edges are NOT in the 
top-150 triplets by vector distance score. The scoring system ranks phone registration 
triplets much higher than device-usage triplets.

Let's check: what is the vector distance of the D000537-related DocumentChunk edges?
We know:
- DocumentChunk e4b4dd9f score in DocumentChunk_text: 0.1427 (decent but not top)
- Entity 'u000062' score in Entity_name: very low (best match)
The triplet scoring uses node1.distance + node2.distance + edge.distance
The D000537 DocumentChunk nodes were NOT vector-indexed in Entity_name -- they are DocumentChunks
and only indexed in DocumentChunk_text.

The GraphCompletionRetriever maps node distances from Entity_name collection.
DocumentChunk nodes that are NOT in Entity_name have distance = penalty (6.5) by default.
So: DocumentChunk e4b4dd9f has vector_distance = 6.5 (not scored!) despite being retrieved.

The fix: DocumentChunk nodes should also be scored against DocumentChunk_text.
"""
import asyncio
import os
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
    
    print(f"\nTotal retrieved edges: {len(retrieved_objects)}")
    print("\n--- Searching for D000537 in retrieved edges ---")
    d537_edges = []
    for edge in retrieved_objects:
        e_str = str(edge)
        if 'd000537' in e_str.lower() or '000537' in e_str.lower():
            d537_edges.append(edge)
    
    if d537_edges:
        print(f"FOUND {len(d537_edges)} D000537-related edges!")
        for e in d537_edges[:5]:
            # Print node names and score
            n1_name = e.node1.attributes.get('name', '')[:50]
            n2_name = e.node2.attributes.get('name', '')[:50]
            n1_dist = e.node1.attributes.get('vector_distance', [])
            n2_dist = e.node2.attributes.get('vector_distance', [])
            e_dist = e.attributes.get('vector_distance', [])
            print(f"  {n1_name} -> {n2_name}")
            print(f"    node1_dist={n1_dist}, node2_dist={n2_dist}, edge_dist={e_dist}")
    else:
        print("D000537 NOT found in top-150 retrieved edges!")
        print("--- Top 5 retrieved edges (by rank) ---")
        for edge in retrieved_objects[:5]:
            n1_name = edge.node1.attributes.get('name', '')[:60]
            n2_name = edge.node2.attributes.get('name', '')[:60]
            n1_dist = edge.node1.attributes.get('vector_distance', [])
            n2_dist = edge.node2.attributes.get('vector_distance', [])
            print(f"  {n1_name} -> {n2_name}")
            print(f"    node1_dist={n1_dist}, node2_dist={n2_dist}")
        
        # Check specific D000537 node distance in the graph
        print("\n--- Checking d000537 node in graph (was it in subgraph?) ---")
        for edge in retrieved_objects:
            n1_name = edge.node1.attributes.get('name', '').lower()
            n2_name = edge.node2.attributes.get('name', '').lower()
            if 'device' in n1_name or 'device' in n2_name or 'hardware' in n1_name or 'hardware' in n2_name:
                print(f"  Device edge: {n1_name[:60]} -> {n2_name[:60]}")
                print(f"    node1_dist={edge.node1.attributes.get('vector_distance', [])}")
                print(f"    node2_dist={edge.node2.attributes.get('vector_distance', [])}")

if __name__ == "__main__":
    asyncio.run(check())
