import asyncio
import os
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.environ["SEND_TELEMETRY"] = "false"

cognee_path = r"E:\project\GraphRAG\cognee-project\cognee\cognee\.cognee_system"
os.environ["COGNEE_SYSTEM_PATH"] = cognee_path

async def debug_q3():
    from cognee.modules.search.types import SearchType
    from cognee.infrastructure.databases.graph import get_graph_engine
    from cognee.infrastructure.databases.vector import get_vector_engine
    from cognee.modules.retrieval.utils.node_edge_vector_search import NodeEdgeVectorSearch
    from cognee.modules.retrieval.utils.brute_force_triplet_search import brute_force_triplet_search
    from cognee.context_global_variables import set_database_global_context_variables
    from uuid import UUID
    
    # Connect to the dataset
    dataset_id = UUID('8e906d43-6b3d-57be-85d7-b3f227db633c')
    principal_id = UUID('1933b72b-d86a-44b5-9e46-2e8894c83db6')
    await set_database_global_context_variables(dataset_id, principal_id)
    
    question = "Which evidence shows frequent contact between users U000342 and U000293 during the 30-day window?"
    print(f"=== Debugging Question: {question} ===")
    
    # 1. Vector Search
    print("\n--- 1. Vector Search ---")
    vector_engine = get_vector_engine()
    vector_search = NodeEdgeVectorSearch(vector_engine=vector_engine)
    collections = [
        "Entity_name",
        "TextSummary_text",
        "EntityType_name",
        "DocumentChunk_text",
        "EdgeType_relationship_name"
    ]
    
    await vector_search.embed_and_retrieve_distances(
        query=question,
        collections=collections,
        wide_search_limit=100
    )
    
    print("Vector Search Results:")
    for collection, results in vector_search.node_distances.items():
        print(f"  {collection}: {len(results)} results")
        for i, res in enumerate(results[:5]):
            print(f"    {i+1}: ID={getattr(res, 'id', None)}, Score={getattr(res, 'score', None)}, Text={getattr(res, 'text', None)[:60] if getattr(res, 'text', None) else ''}")
            
    relevant_ids = vector_search.extract_relevant_node_ids()
    print(f"\nExtracted unique relevant node IDs from vector search: {len(relevant_ids)}")
    print(f"Sample node IDs: {relevant_ids[:10]}")
    
    # Check if target users are in the relevant IDs
    graph_engine = await get_graph_engine()
    
    # Let's find IDs of U000342 and U000293 in KuzuDB
    print("\n--- KuzuDB lookup for target users ---")
    res_users = await graph_engine.query("MATCH (n:Node) WHERE n.name IN ['U000342', 'U000293'] RETURN n.id, n.name, n.type")
    user_ids = []
    for r in res_users:
        print(f"  Found target user in DB: ID={r[0]}, Name={r[1]}, Type={r[2]}")
        user_ids.append(r[0])
        
    for uid in user_ids:
        if uid in relevant_ids:
            print(f"  [OK] Target user ID {uid} IS in the vector search relevant IDs.")
        else:
            print(f"  [!] Target user ID {uid} IS NOT in the vector search relevant IDs!")

    # 2. Neighborhood Projection
    print("\n--- 2. Neighborhood Projection ---")
    seed_node_ids = relevant_ids[:20]
    print(f"Using top 20 seed node IDs for neighborhood (depth=4): {seed_node_ids}")
    
    nodes_data, edges_data = await graph_engine.get_neighborhood(
        node_ids=seed_node_ids,
        depth=4
    )
    
    print(f"Projected Neighborhood: {len(nodes_data)} nodes, {len(edges_data)} edges")
    
    # Check if target users are in the neighborhood nodes
    proj_node_ids = [n[0] for n in nodes_data]
    for uid in user_ids:
        if uid in proj_node_ids:
            print(f"  [OK] Target user {uid} IS in projected neighborhood nodes.")
        else:
            print(f"  [!] Target user {uid} IS NOT in projected neighborhood nodes!")
            
    # Check if there is any path or CallRecord between them in the projected neighborhood
    print("\n--- Paths in Projected Neighborhood ---")
    # Let's query KuzuDB directly to find paths of length up to 4 between target users
    if len(user_ids) == 2:
        path_query = """
        MATCH p = (a:Node)-[r:EDGE*1..4]-(b:Node)
        WHERE a.id = $id1 AND b.id = $id2
        RETURN p
        """
        paths = await graph_engine.query(path_query, {"id1": user_ids[0], "id2": user_ids[1]})
        print(f"Number of paths between the target users of length 1-4 in entire DB: {len(paths)}")
        for i, p in enumerate(paths[:3]):
            print(f"  Path {i+1}:")
            # Let's print path elements
            # In KuzuDB, paths are returned as a struct/list
            print(f"    {p}")
            
    # 3. Running complete triplet search
    print("\n--- 3. Ranked Triplets ---")
    triplets = await brute_force_triplet_search(
        query=question,
        top_k=10,
        neighborhood_depth=4,
        neighborhood_seed_top_k=20,
    )
    
    print(f"Ranked triplets count: {len(triplets)}")
    for i, edge in enumerate(triplets):
        print(f"  Triplet {i+1}:")
        print(f"    Node1: id={edge.node1.id}, type={edge.node1.attributes.get('type')}, name={edge.node1.attributes.get('name')}")
        print(f"    Edge: relationship_name={edge.attributes.get('relationship_name')}")
        print(f"    Node2: id={edge.node2.id}, type={edge.node2.attributes.get('type')}, name={edge.node2.attributes.get('name')}")

if __name__ == "__main__":
    asyncio.run(debug_q3())
