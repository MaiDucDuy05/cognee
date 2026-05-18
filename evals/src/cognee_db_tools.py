"""
Cognee Database Tools - Robust Version (No UNWIND)
==================================================
Fixes KuzuDB 'UNREACHABLE_CODE' assertion error by avoiding UNWIND batches.
Optimized LanceDB indexing to prevent hangs.
"""

import sys
import os
import json
import sqlite3
import asyncio
import argparse
from datetime import datetime, timezone

# Setup Cognee path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
os.environ["SEND_TELEMETRY"] = "false"

DB_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..",
    "cognee", ".cognee_system", "databases", "cognee_db"
)
DB_PATH = os.path.normpath(DB_PATH)


def format_uuid(uid: str) -> str:
    if uid and len(uid) == 32 and '-' not in uid:
        return f"{uid[:8]}-{uid[8:12]}-{uid[12:16]}-{uid[16:20]}-{uid[20:]}"
    return uid


def load_sqlite_nodes():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT slug, label, type, indexed_fields, attributes FROM nodes")
    rows = cursor.fetchall()
    conn.close()
    return rows


def load_sqlite_edges():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT source_node_id, destination_node_id, relationship_name, label, attributes 
        FROM edges
    """)
    rows = cursor.fetchall()
    conn.close()
    return rows


async def cmd_inspect():
    from cognee.infrastructure.databases.graph import get_graph_engine
    from cognee.infrastructure.databases.vector import get_vector_engine

    print("=" * 60)
    print("COGNEE DATABASE INSPECTION")
    print("=" * 60)

    # 1. SQLite
    print("\n[1/3] SQLite (cognee_db)")
    print("-" * 40)
    if not os.path.exists(DB_PATH):
        print(f"  [X] Database not found at {DB_PATH}")
        node_count = 0
    else:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT count(*) FROM nodes")
            node_count = cursor.fetchone()[0]
            cursor.execute("SELECT count(*) FROM edges")
            edge_count = cursor.fetchone()[0]
            print(f"  [OK] Nodes: {node_count}")
            print(f"  [OK] Edges: {edge_count}")
        except Exception as e:
            print(f"  [X] Error: {e}")
            node_count = 0
        finally:
            conn.close()

    # 2. KuzuDB
    print(f"\n[2/3] KuzuDB (Graph Engine)")
    print("-" * 40)
    kuzu_nodes = 0
    try:
        graph_engine = await get_graph_engine()
        result = await graph_engine.query("MATCH (n) RETURN count(n)")
        kuzu_nodes = result[0][0] if result else 0
        result = await graph_engine.query("MATCH ()-[r]->() RETURN count(r)")
        kuzu_edges = result[0][0] if result else 0
        print(f"  {'[OK]' if kuzu_nodes > 0 else '[EMPTY]'} Nodes: {kuzu_nodes}")
        print(f"  {'[OK]' if kuzu_edges > 0 else '[EMPTY]'} Edges: {kuzu_edges}")
    except Exception as e:
        print(f"  [X] Error: {e}")

    # 3. LanceDB
    print(f"\n[3/3] LanceDB (Vector Store)")
    print("-" * 40)
    try:
        vector_engine = get_vector_engine()
        print(f"  - Testing Embedding API ({vector_engine.embedding_engine.__class__.__name__})...")
        test_vector = await vector_engine.embedding_engine.embed_text(["test query"])
        print(f"  [OK] Embedding API working (dim={len(test_vector[0])})")
        
        collections = ["Entity_name", "DocumentChunk_text", "TextSummary_text"]
        for coll in collections:
            try:
                results = await vector_engine.search(collection_name=coll, query_text="test", limit=1)
                print(f"  [OK] {coll}: available ({len(results)} results)")
            except Exception:
                print(f"  [X] {coll}: NOT FOUND")
    except Exception as e:
        print(f"  [X] Embedding API Error: {e}")


async def cmd_migrate(skip_vectors: bool = False):
    from cognee.infrastructure.databases.graph import get_graph_engine
    from cognee.infrastructure.databases.vector import get_vector_engine
    from cognee.infrastructure.databases.vector.lancedb.LanceDBAdapter import IndexSchema
    from cognee.modules.graph.models.EdgeType import EdgeType
    from cognee.modules.engine.utils import generate_node_id

    print("=" * 60)
    print("COGNEE DATABASE MIGRATION (ROBUST)")
    print("=" * 60)

    raw_nodes = load_sqlite_nodes()
    raw_edges = load_sqlite_edges()
    print(f"Source: SQLite has {len(raw_nodes)} nodes, {len(raw_edges)} edges")

    graph_engine = await get_graph_engine()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")

    print("\n[Step 1/3] Migrating nodes to KuzuDB (Safe mode)...")
    vector_items = {}
    node_count = 0

    for slug, label, node_type, indexed_fields_json, attributes_json in raw_nodes:
        node_id = format_uuid(slug)
        try: attrs = json.loads(attributes_json) if attributes_json else {}
        except: attrs = {}
        
        # Merge node into KuzuDB
        name = str(attrs.get("name", label or ""))
        ntype = str(node_type or "")
        extra_props = {k: v for k, v in attrs.items() if k not in ("id", "name", "type") and v is not None}
        
        try:
            q = """
            MERGE (n:Node {id: $id}) 
            ON CREATE SET 
                n.name = $name, n.type = $type, n.properties = $properties,
                n.created_at = timestamp($now), n.updated_at = timestamp($now)
            ON MATCH SET 
                n.name = $name, n.type = $type, n.properties = $properties,
                n.updated_at = timestamp($now)
            """
            await graph_engine.query(q, {
                "id": node_id, "name": name, "type": ntype, 
                "properties": json.dumps(extra_props, default=str), "now": now
            })
            node_count += 1
        except Exception as e:
            if node_count % 100 == 0: print(f"  Error at node {node_id}: {e}")

        # Collect vector data
        try: idx_fields = json.loads(indexed_fields_json) if indexed_fields_json else []
        except: idx_fields = []
        for field in idx_fields:
            val = attrs.get(field, "")
            if val and isinstance(val, str) and val.strip():
                coll = f"{ntype}_{field}"
                if coll not in vector_items: vector_items[coll] = []
                vector_items[coll].append((node_id, val.strip()))
        
        if node_count % 500 == 0 or node_count == len(raw_nodes):
            print(f"  Nodes: {node_count}/{len(raw_nodes)}", end="\r")

    print(f"\n[Step 2/3] Migrating edges to KuzuDB (Safe mode)...")
    edge_count = 0
    for source_id, dest_id, rel_name, label, attrs_json in raw_edges:
        src, dst = format_uuid(source_id), format_uuid(dest_id)
        rname = rel_name or label or "related_to"
        if "relationship_name:" in rname: rname = rname.split(";")[0].replace("relationship_name:", "").strip()
        try: attrs = json.loads(attrs_json) if attrs_json else {}
        except: attrs = {}

        try:
            q = """
            MATCH (from:Node), (to:Node)
            WHERE from.id = $src AND to.id = $dst
            MERGE (from)-[r:EDGE {relationship_name: $rname}]->(to)
            ON CREATE SET r.properties = $props, r.created_at = timestamp($now), r.updated_at = timestamp($now)
            ON MATCH SET r.properties = $props, r.updated_at = timestamp($now)
            """
            await graph_engine.query(q, {
                "src": src, "dst": dst, "rname": rname, 
                "props": json.dumps(attrs, default=str), "now": now
            })
            edge_count += 1
        except Exception: pass

        if edge_count % 500 == 0 or edge_count == len(raw_edges):
            print(f"  Edges: {edge_count}/{len(raw_edges)}", end="\r")

    if not skip_vectors:
        print("\n[Step 3/3] Indexing vectors in LanceDB (Small batches)...")
        vector_engine = get_vector_engine()
        
        # Verify embedding engine first
        print("  - Verifying Embedding API...")
        try:
            await vector_engine.embedding_engine.embed_text(["migration test"])
            print("  [OK] Embedding API is responsive.")
        except Exception as e:
            print(f"  [!] Embedding API failed: {e}. Skipping vector indexing.")
            return

        BATCH_SIZE = 50
        for coll, items in vector_items.items():
            print(f"\n  Collection {coll}: {len(items)} items")
            indexed = 0
            for i in range(0, len(items), BATCH_SIZE):
                batch = items[i:i+BATCH_SIZE]
                dp_list = [IndexSchema(id=item[0], text=item[1]) for item in batch]
                
                try:
                    start_time = asyncio.get_event_loop().time()
                    await asyncio.wait_for(
                        vector_engine.create_data_points(coll, dp_list),
                        timeout=120.0
                    )
                    elapsed = asyncio.get_event_loop().time() - start_time
                    indexed += len(batch)
                    print(f"    Indexed {indexed}/{len(items)} items ({elapsed:.2f}s)", end="\r")
                except asyncio.TimeoutError:
                    print(f"\n    [!] TIMEOUT at batch {i//BATCH_SIZE + 1}!")
                except Exception as e:
                    print(f"\n    [!] ERROR: {e}")
            print(f"\n    Finished {coll}: {indexed}/{len(items)} items.")

    print("\n[OK] Migration complete!")


async def cmd_verify():
    from cognee.infrastructure.databases.graph import get_graph_engine
    from cognee.infrastructure.databases.vector import get_vector_engine
    graph_engine = await get_graph_engine()
    vector_engine = get_vector_engine()
    print("\nKuzuDB Status:")
    res = await graph_engine.query("MATCH (n) RETURN count(n)")
    print(f"  Nodes: {res[0][0] if res else 0}")
    res = await graph_engine.query("MATCH ()-[r]->() RETURN count(r)")
    print(f"  Edges: {res[0][0] if res else 0}")
    print("\nLanceDB Status:")
    for coll in ["Entity_name", "DocumentChunk_text"]:
        try:
            res = await vector_engine.search(collection_name=coll, query_text="test", limit=1)
            print(f"  {coll}: [OK] {len(res)} results")
        except: print(f"  {coll}: [EMPTY]")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["inspect", "migrate", "verify"])
    parser.add_argument("--skip-vectors", action="store_true")
    args = parser.parse_args()
    if args.command == "inspect": asyncio.run(cmd_inspect())
    elif args.command == "migrate": asyncio.run(cmd_migrate(skip_vectors=args.skip_vectors))
    elif args.command == "verify": asyncio.run(cmd_verify())

if __name__ == "__main__":
    main()
