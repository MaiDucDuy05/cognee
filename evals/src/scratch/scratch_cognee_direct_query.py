import asyncio
import os
import sys
import json
from uuid import UUID

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
os.environ["SEND_TELEMETRY"] = "false"

cognee_path = r"E:\project\GraphRAG\cognee-project\cognee\cognee\.cognee_system"
os.environ["COGNEE_SYSTEM_PATH"] = cognee_path

async def run_queries():
    from cognee.context_global_variables import set_database_global_context_variables
    from cognee.infrastructure.databases.graph import get_graph_engine
    from cognee.infrastructure.databases.vector import get_vector_engine
    
    # Use exact dataset ID and owner ID from SQLite dataset_database table
    dataset_id = UUID('8e906d43-6b3d-57be-85d7-b3f227db633c')
    principal_id = UUID('1933b72b-d86a-44b5-9e46-2e8894c83db6')
    
    await set_database_global_context_variables(dataset_id, principal_id)
    
    print("--- Getting Graph Engine ---")
    graph_engine = await get_graph_engine()
    print(f"Graph engine type: {type(graph_engine)}")
    
    # 1. Inspect nodes count
    print("\n--- 1. Node and Edge Counts ---")
    res = await graph_engine.query("MATCH (n) RETURN labels(n), count(n)")
    for r in res:
        print(f"  Labels: {r[0]}, Count: {r[1]}")
        
    res = await graph_engine.query("MATCH ()-[r]->() RETURN label(r), count(r)")
    for r in res:
        print(f"  Relationship Label: {r[0]}, Count: {r[1]}")
        
    # 2. Check Node types in properties
    print("\n--- 2. Node Type attribute distribution ---")
    res = await graph_engine.query("MATCH (n:Node) RETURN n.type, count(n) ORDER BY count(n) DESC LIMIT 15")
    for r in res:
        print(f"  Type '{r[0]}': {r[1]} nodes")
        
    # 3. Check Edge relationship_name distribution
    print("\n--- 3. Edge relationship_name distribution ---")
    res = await graph_engine.query("MATCH ()-[r]->() RETURN r.relationship_name, count(r) ORDER BY count(r) DESC LIMIT 20")
    for r in res:
        print(f"  Relationship '{r[0]}': {r[1]} edges")

    # 4. Check for target users: U000342 and U000293
    print("\n--- 4. Target Users Lookup ---")
    res = await graph_engine.query("MATCH (n:Node) WHERE n.name IN ['U000342', 'U000293'] RETURN n.id, n.name, n.type, n.properties")
    user_ids = []
    for r in res:
        print(f"  ID: {r[0]}, Name: {r[1]}, Type: {r[2]}")
        user_ids.append(r[0])
        try:
            props = json.loads(r[3])
            print(f"    Properties: {props}")
        except Exception as e:
            print(f"    Properties raw: {r[3]}")
            
    # 5. Check direct paths or connections between these two users
    print("\n--- 5. Direct connections (up to 4 hops) ---")
    if len(user_ids) == 2:
        # Let's find any paths of length 1 to 4 between these two specific IDs
        res = await graph_engine.query(
            "MATCH p = (a:Node)-[r*1..4]-(b:Node) "
            "WHERE a.id = $id1 AND b.id = $id2 "
            "RETURN length(r), [x IN r | x.relationship_name] LIMIT 10",
            {"id1": user_ids[0], "id2": user_ids[1]}
        )
        print(f"Found {len(res)} paths:")
        for i, r in enumerate(res):
            print(f"  Path {i+1}: Length={r[0]}, Relations={r[1]}")
            
    # 6. Check 1-hop neighbors of target users
    print("\n--- 6. 1-hop neighbors ---")
    for uid in user_ids:
        res = await graph_engine.query(
            "MATCH (n:Node)-[r]->(m:Node) WHERE n.id = $id "
            "RETURN m.name, m.type, r.relationship_name LIMIT 10",
            {"id": uid}
        )
        print(f"\n  Outgoing from User ID {uid}:")
        for r in res:
            print(f"    -> {r[0]} (type={r[1]}) via [{r[2]}]")

if __name__ == "__main__":
    asyncio.run(run_queries())
