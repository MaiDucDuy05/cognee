"""
Rebuild KuzuDB using the CORRECT environment (ladybug 0.16.0 from evals/src/.venv).
This patches call edges into the graph and rebuilds KuzuDB from SQLite.
"""
import sqlite3
import json
import re
import uuid
import os
import sys
from datetime import datetime, timezone

# ── Config ──
DB_DIR = r"E:\project\GraphRAG\cognee-project\cognee\cognee\.cognee_system\databases"
SQLITE_DB = os.path.join(DB_DIR, "cognee_db")
DATASET_OWNER = "1933b72b-d86a-44b5-9e46-2e8894c83db6"
DATASET_ID = "8e906d43-6b3d-57be-85d7-b3f227db633c"
DATASET_KUZU = os.path.join(DB_DIR, DATASET_OWNER, f"{DATASET_ID}.pkl")
USER_ID = "1933b72bd86a44b59e462e8894c83db6"

# ── Step 1: Ensure call edges exist in SQLite ──
print("Step 1: Checking call edges in SQLite...")
conn = sqlite3.connect(SQLITE_DB)
c = conn.cursor()

c.execute("SELECT COUNT(*) FROM edges WHERE relationship_name = 'called'")
existing_calls = c.fetchone()[0]
print(f"  Existing 'called' edges: {existing_calls}")

if existing_calls == 0:
    print("  No call edges found. Parsing DocumentChunks...")
    c.execute("""
        SELECT slug, attributes FROM nodes 
        WHERE type = 'DocumentChunk' AND attributes LIKE '%caller%' AND attributes LIKE '%callee%'
    """)
    chunks = c.fetchall()
    
    pattern = re.compile(
        r"ID:\s*(C\d+)\).*?"
        r"caller\s*\+?(\d+).*?"
        r"callee\s*\+?(\d+).*?"
        r"starting at\s*(\S+).*?"
        r"lasted for\s*(\d+)\s*seconds",
        re.DOTALL
    )
    
    call_records = []
    for slug, attrs_json in chunks:
        attrs = json.loads(attrs_json)
        text = attrs.get("text", "")
        m = pattern.search(text)
        if m:
            call_records.append({
                "call_id": m.group(1), "caller": m.group(2),
                "callee": m.group(3), "start_time": m.group(4),
                "duration_seconds": int(m.group(5)), "chunk_slug": slug,
            })
    
    # Build phone->slug mapping
    all_phones = set()
    for cr in call_records:
        all_phones.add(cr["caller"])
        all_phones.add(cr["callee"])
    
    phone_to_slug = {}
    for phone in all_phones:
        patt = f'%"name": "{phone}"%'
        c.execute("SELECT slug FROM nodes WHERE type = 'Entity' AND attributes LIKE ? LIMIT 1", (patt,))
        row = c.fetchone()
        if row:
            phone_to_slug[phone] = row[0]
    
    # Insert call edges
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")
    inserted = 0
    for cr in call_records:
        src_slug = phone_to_slug.get(cr["caller"])
        dst_slug = phone_to_slug.get(cr["callee"])
        if not src_slug or not dst_slug:
            continue
        edge_id = uuid.uuid5(uuid.NAMESPACE_URL, f"call:{cr['call_id']}").hex
        edge_slug = uuid.uuid5(uuid.NAMESPACE_URL, f"call_slug:{cr['call_id']}").hex
        data_id = uuid.uuid5(uuid.NAMESPACE_URL, f"call_data:{cr['call_id']}").hex
        edge_attrs = json.dumps({
            "call_id": cr["call_id"], "start_time": cr["start_time"],
            "duration_seconds": cr["duration_seconds"],
            "caller": cr["caller"], "callee": cr["callee"],
        })
        try:
            c.execute("""
                INSERT INTO edges (id, slug, user_id, data_id, dataset_id,
                                 source_node_id, destination_node_id,
                                 relationship_name, label, attributes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (edge_id, edge_slug, USER_ID, data_id, DATASET_ID.replace("-",""),
                  src_slug, dst_slug, "called", "called", edge_attrs, now))
            inserted += 1
        except Exception as e:
            pass
    conn.commit()
    print(f"  Inserted {inserted} call edges into SQLite")
else:
    print("  Call edges already exist, skipping SQLite patch")

# ── Step 2: Delete old KuzuDB ──
print("\nStep 2: Deleting old KuzuDB...")
for path in [DATASET_KUZU, DATASET_KUZU + ".lock"]:
    if os.path.exists(path):
        try:
            os.remove(path)
            print(f"  Deleted: {os.path.basename(path)}")
        except Exception as e:
            print(f"  Failed: {e}")
# Also delete any WAL files in the dataset dir
dataset_dir = os.path.join(DB_DIR, DATASET_OWNER)
if os.path.isdir(dataset_dir):
    for f in os.listdir(dataset_dir):
        if f.startswith(DATASET_ID) and f != f"{DATASET_ID}.pkl":
            try:
                os.remove(os.path.join(dataset_dir, f))
                print(f"  Deleted: {f}")
            except Exception as e:
                print(f"  Failed: {e}")

# ── Step 3: Rebuild KuzuDB with ladybug/kuzu 0.16.0 ──
print("\nStep 3: Rebuilding KuzuDB with current environment...")
try:
    import ladybug as graph_db
    print(f"  Using: ladybug {graph_db.__version__}")
except ImportError:
    import kuzu as graph_db
    print(f"  Using: kuzu {graph_db.__version__}")

os.makedirs(os.path.dirname(DATASET_KUZU), exist_ok=True)
db = graph_db.Database(DATASET_KUZU)
gconn = graph_db.Connection(db)

# Create schema
gconn.execute("""
    CREATE NODE TABLE IF NOT EXISTS Node(
        id STRING PRIMARY KEY,
        name STRING,
        type STRING,
        created_at TIMESTAMP,
        updated_at TIMESTAMP,
        properties STRING
    )
""")
gconn.execute("""
    CREATE REL TABLE IF NOT EXISTS EDGE(
        FROM Node TO Node,
        relationship_name STRING,
        created_at TIMESTAMP,
        updated_at TIMESTAMP,
        properties STRING
    )
""")
print("  Schema created")

# ── Step 4: Insert nodes ──
print("\nStep 4: Migrating nodes from SQLite...")
c.execute("SELECT DISTINCT slug, type, attributes FROM nodes")
rows = c.fetchall()

slug_map = {}
for slug, ntype, attrs_json in rows:
    slug_map[slug] = (ntype, attrs_json)

print(f"  Total unique nodes: {len(slug_map)}")
now_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3]
inserted_nodes = 0
errors = 0

for slug, (ntype, attrs_json) in slug_map.items():
    attrs = json.loads(attrs_json) if attrs_json else {}
    name = attrs.get("name", attrs.get("text", "")[:100])
    if len(slug) == 32 and "-" not in slug:
        formatted = f"{slug[:8]}-{slug[8:12]}-{slug[12:16]}-{slug[16:20]}-{slug[20:]}"
    else:
        formatted = slug
    props = json.dumps(attrs)
    try:
        gconn.execute(
            "MERGE (n:Node {id: $id}) "
            "ON CREATE SET n.name = $name, n.type = $type, n.properties = $props, "
            "n.created_at = timestamp($now), n.updated_at = timestamp($now) "
            "ON MATCH SET n.name = $name, n.type = $type, n.properties = $props, "
            "n.updated_at = timestamp($now)",
            {"id": formatted, "name": name[:200] if name else "", "type": ntype or "",
             "props": props, "now": now_ts}
        )
        inserted_nodes += 1
    except Exception as e:
        errors += 1
        if errors <= 3:
            print(f"  Node error: {e}")
    if inserted_nodes % 1000 == 0 and inserted_nodes > 0:
        print(f"  Nodes: {inserted_nodes}/{len(slug_map)}", end="\r")

print(f"  Nodes inserted: {inserted_nodes} (errors: {errors})   ")

# ── Step 5: Insert edges ──
print("\nStep 5: Migrating edges from SQLite...")
c.execute("SELECT DISTINCT source_node_id, destination_node_id, relationship_name, attributes FROM edges")
edge_rows = c.fetchall()
print(f"  Total edges from SQLite: {len(edge_rows)}")

inserted_edges = 0
edge_errors = 0

for src, dst, rel_name, attrs_json in edge_rows:
    if len(src) == 32 and "-" not in src:
        src_fmt = f"{src[:8]}-{src[8:12]}-{src[12:16]}-{src[16:20]}-{src[20:]}"
    else:
        src_fmt = src
    if len(dst) == 32 and "-" not in dst:
        dst_fmt = f"{dst[:8]}-{dst[8:12]}-{dst[12:16]}-{dst[16:20]}-{dst[20:]}"
    else:
        dst_fmt = dst
    props = attrs_json or "{}"
    try:
        gconn.execute(
            "MATCH (from:Node), (to:Node) "
            "WHERE from.id = $src AND to.id = $dst "
            "MERGE (from)-[r:EDGE {relationship_name: $rname}]->(to) "
            "ON CREATE SET r.properties = $props, r.created_at = timestamp($now), r.updated_at = timestamp($now) "
            "ON MATCH SET r.properties = $props, r.updated_at = timestamp($now)",
            {"src": src_fmt, "dst": dst_fmt, "rname": rel_name or "",
             "props": props, "now": now_ts}
        )
        inserted_edges += 1
    except Exception as e:
        edge_errors += 1
        if edge_errors <= 3:
            print(f"  Edge error: {e}")
    if inserted_edges % 1000 == 0 and inserted_edges > 0:
        print(f"  Edges: {inserted_edges}/{len(edge_rows)}", end="\r")

print(f"  Edges inserted: {inserted_edges} (errors: {edge_errors})   ")

# ── Step 6: Verify ──
print("\nStep 6: Verification...")
result = gconn.execute("MATCH (n) RETURN count(n)")
print(f"  KuzuDB nodes: {result.get_next()[0]}")

result = gconn.execute("MATCH ()-[r]->() RETURN count(r)")
print(f"  KuzuDB edges: {result.get_next()[0]}")

result = gconn.execute("MATCH ()-[r:EDGE]->() WHERE r.relationship_name = 'called' RETURN count(r)")
print(f"  'called' edges: {result.get_next()[0]}")

result = gconn.execute("""
    MATCH (a:Node)-[r:EDGE]->(b:Node) 
    WHERE a.name = '15550000342' AND b.name = '15550000293' AND r.relationship_name = 'called'
    RETURN count(r)
""")
print(f"  342 -> 293 call edges: {result.get_next()[0]}")

db.close()
conn.close()

print("\n[OK] KuzuDB rebuild complete with correct environment!")
print(f"  Database: {DATASET_KUZU}")
print("\nNow run benchmark with: $env:SKIP_INDEXING='true'; uv run python run_local_test.py")
