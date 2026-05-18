"""
PATCH: Parse call DocumentChunks and insert call edges into the graph.
Adds 'called' edges between phone number Entity nodes.
"""
import sqlite3
import json
import re
import uuid
from datetime import datetime, timezone

DB = r"E:\project\GraphRAG\cognee-project\cognee\cognee\.cognee_system\databases\cognee_db"
USER_ID = "1933b72bd86a44b59e462e8894c83db6"
DATASET_ID = "8e906d436b3d57be85d7b3f227db633c"

conn = sqlite3.connect(DB)
c = conn.cursor()

# ── Step 1: Parse all call DocumentChunks ──────────────────────────────────
print("Step 1: Parsing call DocumentChunks...")
c.execute("""
    SELECT slug, attributes FROM nodes 
    WHERE type = 'DocumentChunk' AND attributes LIKE '%caller%' AND attributes LIKE '%callee%'
""")
chunks = c.fetchall()
print(f"  Found {len(chunks)} call-related chunks")

# Regex pattern for call data
# "A voice communication (ID: C000114) was established from caller +15550000293 to callee +15550000342 starting at 2025-01-09T11:10:49Z. The interaction lasted for 819 seconds."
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
            "call_id": m.group(1),
            "caller": m.group(2),
            "callee": m.group(3),
            "start_time": m.group(4),
            "duration_seconds": int(m.group(5)),
            "chunk_slug": slug,
        })

print(f"  Parsed {len(call_records)} call records")
if call_records:
    print(f"  Sample: {call_records[0]['caller']} -> {call_records[0]['callee']} ({call_records[0]['duration_seconds']}s)")

# ── Step 2: Build phone→Entity slug mapping ────────────────────────────────
print("\nStep 2: Building phone Entity slug mapping...")
all_phones = set()
for cr in call_records:
    all_phones.add(cr["caller"])
    all_phones.add(cr["callee"])

phone_to_slug = {}
for phone in all_phones:
    # Entity nodes are stored with name like "15550000342" (no +)
    patt = f'%"name": "{phone}"%'
    c.execute("""
        SELECT slug FROM nodes 
        WHERE type = 'Entity' AND attributes LIKE ?
        LIMIT 1
    """, (patt,))
    row = c.fetchone()
    if row:
        phone_to_slug[phone] = row[0]

print(f"  Mapped {len(phone_to_slug)}/{len(all_phones)} phone numbers to Entity slugs")
missing = all_phones - set(phone_to_slug.keys())
if missing:
    print(f"  Missing mappings for: {list(missing)[:5]}...")

# ── Step 3: Create 'called' edges ──────────────────────────────────────────
print("\nStep 3: Creating call edges...")
now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")
edges_to_insert = []
skipped = 0

for cr in call_records:
    src_slug = phone_to_slug.get(cr["caller"])
    dst_slug = phone_to_slug.get(cr["callee"])
    if not src_slug or not dst_slug:
        skipped += 1
        continue

    edge_id = uuid.uuid5(uuid.NAMESPACE_URL, f"call:{cr['call_id']}").hex
    edge_slug = uuid.uuid5(uuid.NAMESPACE_URL, f"call_slug:{cr['call_id']}").hex
    data_id = uuid.uuid5(uuid.NAMESPACE_URL, f"call_data:{cr['call_id']}").hex

    edge_attrs = json.dumps({
        "call_id": cr["call_id"],
        "start_time": cr["start_time"],
        "duration_seconds": cr["duration_seconds"],
        "caller": cr["caller"],
        "callee": cr["callee"],
    })

    edges_to_insert.append((
        edge_id,        # id
        edge_slug,      # slug
        USER_ID,        # user_id
        data_id,        # data_id
        DATASET_ID,     # dataset_id
        src_slug,       # source_node_id (caller Entity)
        dst_slug,       # destination_node_id (callee Entity)
        "called",       # relationship_name
        "called",       # label
        edge_attrs,     # attributes
        now,            # created_at
    ))

print(f"  Prepared {len(edges_to_insert)} edges ({skipped} skipped due to missing phone entities)")

# ── Step 4: Check for duplicates and insert ────────────────────────────────
print("\nStep 4: Inserting into SQLite...")

# Check existing call edges
c.execute("SELECT COUNT(*) FROM edges WHERE relationship_name = 'called'")
existing = c.fetchone()[0]
print(f"  Existing 'called' edges: {existing}")

if existing > 0:
    print("  Removing old 'called' edges first...")
    c.execute("DELETE FROM edges WHERE relationship_name = 'called'")
    conn.commit()

inserted = 0
for edge in edges_to_insert:
    try:
        c.execute("""
            INSERT INTO edges (id, slug, user_id, data_id, dataset_id,
                             source_node_id, destination_node_id,
                             relationship_name, label, attributes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, edge)
        inserted += 1
    except Exception as e:
        print(f"  Error inserting edge: {e}")

conn.commit()
print(f"  Inserted {inserted} 'called' edges into SQLite")

# ── Step 5: Verify ─────────────────────────────────────────────────────────
print("\nStep 5: Verification...")
c.execute("SELECT COUNT(*) FROM edges WHERE relationship_name = 'called'")
print(f"  Total 'called' edges in SQLite: {c.fetchone()[0]}")

# Check connectivity between U000342 and U000293 phones
c.execute("""
    SELECT e.relationship_name, e.attributes
    FROM edges e
    WHERE e.relationship_name = 'called'
    AND (
        (e.source_node_id = ? AND e.destination_node_id = ?)
        OR (e.source_node_id = ? AND e.destination_node_id = ?)
    )
""", (
    phone_to_slug.get("15550000342", ""),
    phone_to_slug.get("15550000293", ""),
    phone_to_slug.get("15550000293", ""),
    phone_to_slug.get("15550000342", ""),
))
q3_edges = c.fetchall()
print(f"  Edges between phone 342 <-> 293: {len(q3_edges)}")
for e in q3_edges:
    attrs = json.loads(e[1])
    print(f"    {attrs['caller']} -> {attrs['callee']} ({attrs['duration_seconds']}s, {attrs['call_id']})")

# Show summary of all unique caller-callee pairs
c.execute("""
    SELECT json_extract(attributes, '$.caller'), json_extract(attributes, '$.callee'), COUNT(*)
    FROM edges
    WHERE relationship_name = 'called'
    GROUP BY json_extract(attributes, '$.caller'), json_extract(attributes, '$.callee')
    ORDER BY COUNT(*) DESC
    LIMIT 10
""")
print(f"\n  Top 10 caller-callee pairs:")
for r in c.fetchall():
    print(f"    {r[0]} -> {r[1]}: {r[2]} calls")

conn.close()
print("\n[OK] SQLite patch complete!")
print("\nNext: Run 'cognee_db_tools.py migrate' to sync edges to KuzuDB")
