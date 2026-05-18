"""Debug Q3: Direct KuzuDB access to trace U000342 <-> U000293 paths."""
import asyncio
import os
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
os.environ["SEND_TELEMETRY"] = "false"

# Direct Kuzu access - bypass Cognee's version check
KUZU_DB_PATH = r"E:\project\GraphRAG\cognee-project\cognee\cognee\.cognee_system\databases\1933b72b-d86a-44b5-9e46-2e8894c83db6\8e906d43-6b3d-57be-85d7-b3f227db633c.pkl"

async def debug_q3():
    import kuzu
    
    print(f"Kuzu version: {kuzu.__version__}")
    print(f"DB path: {KUZU_DB_PATH}")
    print(f"Exists: {os.path.isdir(KUZU_DB_PATH)}")
    
    db = kuzu.Database(KUZU_DB_PATH, read_only=True)
    conn = kuzu.Connection(db)
    
    print("=" * 70)
    print("DEBUG Q3: Tracing graph around U000342 and U000293")
    print("=" * 70)

    def run_query(cypher, params=None):
        result = conn.execute(cypher, params or {})
        rows = []
        while result.has_next():
            rows.append(result.get_next())
        return rows

    # 1. Graph stats
    print("\n--- 1. Graph stats ---")
    rows = run_query("MATCH (n) RETURN labels(n) AS lbl, count(n) AS cnt")
    for r in rows:
        print(f"  Node label {r[0]}: {r[1]}")
    
    rows = run_query("MATCH ()-[r]->() RETURN label(r) AS lbl, count(r) AS cnt")
    for r in rows:
        print(f"  Edge label {r[0]}: {r[1]}")

    # 2. Find target users
    print("\n--- 2. Find target users ---")
    rows = run_query(
        "MATCH (n:Node) WHERE n.name CONTAINS 'U000342' OR n.name CONTAINS 'U000293' "
        "RETURN n.id, n.name, n.type"
    )
    user_ids = []
    for r in rows:
        print(f"  ID={r[0]}, Name={r[1]}, Type={r[2]}")
        user_ids.append(r[0])

    if not user_ids:
        print("  [!] No exact match. Trying broader search...")
        rows = run_query(
            "MATCH (n:Node) WHERE n.name CONTAINS '342' OR n.name CONTAINS '293' "
            "RETURN n.id, n.name, n.type LIMIT 30"
        )
        for r in rows:
            print(f"  ID={r[0]}, Name={r[1]}, Type={r[2]}")
            user_ids.append(r[0])

    # 3. Node types distribution
    print("\n--- 3. Node type distribution ---")
    rows = run_query("MATCH (n:Node) RETURN n.type, count(n) ORDER BY count(n) DESC LIMIT 15")
    for r in rows:
        print(f"  Type '{r[0]}': {r[1]} nodes")

    # 4. Edge relationship_name distribution
    print("\n--- 4. Edge relationship distribution ---")
    rows = run_query("MATCH ()-[r]->() RETURN r.relationship_name, count(r) ORDER BY count(r) DESC LIMIT 20")
    for r in rows:
        print(f"  '{r[0]}': {r[1]} edges")

    # 5. 1-hop neighbors of target users
    print("\n--- 5. 1-hop neighbors ---")
    for uid in user_ids[:4]:
        rows = run_query(
            "MATCH (n:Node)-[r]->(m:Node) WHERE n.id = $id "
            "RETURN m.name, m.type, r.relationship_name LIMIT 15",
            {"id": uid}
        )
        print(f"\n  Outgoing from '{uid[:20]}...':")
        for r in rows:
            print(f"    -> {r[0]} (type={r[1]}) via [{r[2]}]")

        rows = run_query(
            "MATCH (n:Node)<-[r]-(m:Node) WHERE n.id = $id "
            "RETURN m.name, m.type, r.relationship_name LIMIT 15",
            {"id": uid}
        )
        print(f"  Incoming:")
        for r in rows:
            print(f"    <- {r[0]} (type={r[1]}) via [{r[2]}]")

    # 6. Search for phone numbers
    print("\n--- 6. Phone numbers ---")
    rows = run_query(
        "MATCH (n:Node) WHERE n.name CONTAINS '15550000342' OR n.name CONTAINS '15550000293' "
        "OR n.name CONTAINS '+1555' "
        "RETURN n.id, n.name, n.type LIMIT 20"
    )
    phone_ids = []
    for r in rows:
        print(f"  Phone: ID={r[0][:20]}..., Name={r[1]}, Type={r[2]}")
        phone_ids.append(r[0])

    # 7. Search for 'call' or 'contact' edges
    print("\n--- 7. Edges containing 'call' or 'contact' ---")
    rows = run_query(
        "MATCH (a:Node)-[r]->(b:Node) "
        "WHERE r.relationship_name CONTAINS 'call' OR r.relationship_name CONTAINS 'contact' "
        "RETURN a.name, r.relationship_name, b.name LIMIT 20"
    )
    for r in rows:
        print(f"  {r[0]} --[{r[1]}]--> {r[2]}")
    if not rows:
        print("  No edges with 'call' or 'contact' in relationship_name")

    # 8. Any paths between user entities (up to 4 hops)
    print("\n--- 8. Paths between users (up to 4 hops) ---")
    all_ids = list(set(user_ids + phone_ids))[:6]
    for i in range(len(all_ids)):
        for j in range(i+1, len(all_ids)):
            try:
                rows = run_query(
                    f"MATCH (a:Node)-[r*1..4]-(b:Node) "
                    f"WHERE a.id = $id1 AND b.id = $id2 "
                    f"RETURN [x IN r | x.relationship_name] LIMIT 3",
                    {"id1": all_ids[i], "id2": all_ids[j]}
                )
                if rows:
                    print(f"  {all_ids[i][:12]}..{all_ids[j][:12]}: {len(rows)} paths")
                    for p in rows[:2]:
                        print(f"    via: {p[0]}")
                else:
                    print(f"  {all_ids[i][:12]}..{all_ids[j][:12]}: NO PATH")
            except Exception as e:
                print(f"  {all_ids[i][:12]}..{all_ids[j][:12]}: Error: {str(e)[:80]}")

    # 9. Sample DocumentChunk nodes containing call info
    print("\n--- 9. DocumentChunks mentioning 'call' ---")
    rows = run_query(
        "MATCH (n:Node) WHERE n.type = 'DocumentChunk' AND n.name CONTAINS 'call' "
        "RETURN n.id, n.name, n.properties LIMIT 5"
    )
    for r in rows:
        print(f"  ID={r[0][:20]}, Name={r[1][:60]}")
    if not rows:
        rows = run_query(
            "MATCH (n:Node) WHERE n.type CONTAINS 'Chunk' OR n.type CONTAINS 'chunk' "
            "RETURN n.id, n.name, n.type LIMIT 5"
        )
        if rows:
            print("  Found chunk nodes:")
            for r in rows:
                print(f"  ID={r[0][:20]}, Name={r[1][:60]}, Type={r[2]}")
        else:
            print("  No chunk nodes found")

    db.close()
    print("\n[DONE]")

if __name__ == "__main__":
    asyncio.run(debug_q3())
