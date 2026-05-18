"""Debug Q3: Trace exact graph structure around U000342 and U000293."""
import asyncio
import os
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.environ["SEND_TELEMETRY"] = "false"

async def debug_q3():
    from cognee.infrastructure.databases.graph import get_graph_engine
    from cognee.infrastructure.databases.vector import get_vector_engine

    graph_engine = await get_graph_engine()
    vector_engine = get_vector_engine()

    print("=" * 70)
    print("DEBUG Q3: Tracing graph around U000342 and U000293")
    print("=" * 70)

    # 1. Find target user nodes
    print("\n--- 1. Find target users ---")
    res = await graph_engine.query(
        "MATCH (n:Node) WHERE n.name CONTAINS 'U000342' OR n.name CONTAINS 'U000293' "
        "RETURN n.id, n.name, n.type, n.properties"
    )
    user_ids = []
    for r in res:
        print(f"  ID={r[0]}, Name={r[1]}, Type={r[2]}")
        if r[3]:
            try:
                props = json.loads(r[3]) if isinstance(r[3], str) else r[3]
                print(f"    Properties: {json.dumps(props, indent=4, default=str)[:300]}")
            except: pass
        user_ids.append(r[0])

    if len(user_ids) < 2:
        print("  [!] Could not find both users. Let's search more broadly.")
        res2 = await graph_engine.query(
            "MATCH (n:Node) WHERE n.name CONTAINS '342' OR n.name CONTAINS '293' "
            "OR n.name CONTAINS '15550000342' OR n.name CONTAINS '15550000293' "
            "RETURN n.id, n.name, n.type LIMIT 20"
        )
        for r in res2:
            print(f"  ID={r[0]}, Name={r[1]}, Type={r[2]}")
            if r[0] not in user_ids:
                user_ids.append(r[0])

    # 2. Get 1-hop neighbors of each user
    print("\n--- 2. 1-hop neighbors ---")
    for uid in user_ids[:4]:
        res = await graph_engine.query(
            "MATCH (n:Node)-[r]->(m:Node) WHERE n.id = $id "
            "RETURN m.id, m.name, m.type, r.relationship_name LIMIT 10",
            {"id": uid}
        )
        print(f"\n  Outgoing from {uid}:")
        for r in res:
            print(f"    -> {r[1]} (type={r[2]}) via [{r[3]}]")

        res = await graph_engine.query(
            "MATCH (n:Node)<-[r]-(m:Node) WHERE n.id = $id "
            "RETURN m.id, m.name, m.type, r.relationship_name LIMIT 10",
            {"id": uid}
        )
        print(f"  Incoming to {uid}:")
        for r in res:
            print(f"    <- {r[1]} (type={r[2]}) via [{r[3]}]")

    # 3. Find phone numbers
    print("\n--- 3. Search for phone numbers ---")
    res = await graph_engine.query(
        "MATCH (n:Node) WHERE n.name CONTAINS '15550000342' OR n.name CONTAINS '15550000293' "
        "RETURN n.id, n.name, n.type LIMIT 10"
    )
    phone_ids = []
    for r in res:
        print(f"  Phone: ID={r[0]}, Name={r[1]}, Type={r[2]}")
        phone_ids.append(r[0])

    # 4. Try 2-hop path between any pair of target entities
    print("\n--- 4. Paths between entities (up to 4 hops) ---")
    all_target_ids = list(set(user_ids + phone_ids))
    for i in range(len(all_target_ids)):
        for j in range(i+1, len(all_target_ids)):
            id1, id2 = all_target_ids[i], all_target_ids[j]
            try:
                res = await graph_engine.query(
                    f"MATCH (a:Node)-[r*1..4]-(b:Node) "
                    f"WHERE a.id = $id1 AND b.id = $id2 "
                    f"RETURN length(r) LIMIT 5",
                    {"id1": id1, "id2": id2}
                )
                if res:
                    print(f"  Path {id1[:8]}..{id2[:8]}: Found {len(res)} paths, lengths: {[r[0] for r in res]}")
                else:
                    print(f"  Path {id1[:8]}..{id2[:8]}: NO PATH found in 4 hops")
            except Exception as e:
                print(f"  Path {id1[:8]}..{id2[:8]}: Error: {e}")

    # 5. Check vector search for this query
    print("\n--- 5. Vector search results ---")
    query = "frequent contact between users U000342 and U000293"
    for coll in ["Entity_name", "DocumentChunk_text", "TextSummary_text"]:
        try:
            results = await vector_engine.search(
                collection_name=coll, query_text=query, limit=5
            )
            print(f"\n  {coll}: {len(results)} results")
            for i, r in enumerate(results):
                rid = getattr(r, 'id', None)
                score = getattr(r, 'score', None)
                text = str(getattr(r, 'payload', None) or getattr(r, 'text', '') or '')[:120]
                print(f"    {i+1}: id={str(rid)[:12]}.. score={score:.4f} text={text}")
        except Exception as e:
            print(f"\n  {coll}: ERROR - {e}")

    # 6. Check total graph stats
    print("\n--- 6. Graph stats ---")
    res = await graph_engine.query("MATCH (n:Node) RETURN n.type, count(n) ORDER BY count(n) DESC")
    for r in res:
        print(f"  Type '{r[0]}': {r[1]} nodes")

    res = await graph_engine.query("MATCH ()-[r]->() RETURN r.relationship_name, count(r) ORDER BY count(r) DESC LIMIT 20")
    print("\n  Edge types:")
    for r in res:
        print(f"    '{r[0]}': {r[1]} edges")

if __name__ == "__main__":
    asyncio.run(debug_q3())
