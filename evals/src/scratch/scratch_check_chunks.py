"""Check what raw DocumentChunk text looks like for call-related data."""
import sqlite3, json

DB = r"E:\project\GraphRAG\cognee-project\cognee\cognee\.cognee_system\databases\cognee_db"
conn = sqlite3.connect(DB)
c = conn.cursor()

# 1. Find DocumentChunks that mention both phone numbers (call records)
c.execute("""
    SELECT attributes FROM nodes 
    WHERE type = 'DocumentChunk' 
    AND (attributes LIKE '%15550000342%' AND attributes LIKE '%15550000293%')
    LIMIT 3
""")
rows = c.fetchall()
print(f"=== DocumentChunks mentioning BOTH 342 AND 293: {len(rows)} ===")
for i, r in enumerate(rows):
    attrs = json.loads(r[0])
    text = attrs.get("text", "NO TEXT")
    print(f"\n--- Chunk {i+1} ---")
    print(text[:500])

# 2. Find DocumentChunks that mention "call" and any of our target phones
c.execute("""
    SELECT attributes FROM nodes 
    WHERE type = 'DocumentChunk' 
    AND attributes LIKE '%call%'
    AND (attributes LIKE '%15550000342%' OR attributes LIKE '%15550000293%')
    LIMIT 3
""")
rows2 = c.fetchall()
print(f"\n=== DocumentChunks with 'call' + target phones: {len(rows2)} ===")
for i, r in enumerate(rows2):
    attrs = json.loads(r[0])
    text = attrs.get("text", "NO TEXT")
    print(f"\n--- Chunk {i+1} ---")
    print(text[:500])

# 3. Show a sample of ANY call-related DocumentChunk
c.execute("""
    SELECT attributes FROM nodes 
    WHERE type = 'DocumentChunk' 
    AND attributes LIKE '%call%'
    LIMIT 3
""")
rows3 = c.fetchall()
print(f"\n=== Sample call-related DocumentChunks: {len(rows3)} ===")
for i, r in enumerate(rows3):
    attrs = json.loads(r[0])
    text = attrs.get("text", "NO TEXT")
    print(f"\n--- Chunk {i+1} ---")
    print(text[:500])

# 4. Count total call-related chunks
c.execute("SELECT COUNT(*) FROM nodes WHERE type='DocumentChunk' AND attributes LIKE '%call%'")
print(f"\nTotal call-related DocumentChunks: {c.fetchone()[0]}")

# 5. Show distinct TextDocument sources
c.execute("""
    SELECT DISTINCT json_extract(n2.attributes, '$.name'), COUNT(*)
    FROM edges e
    JOIN nodes n1 ON e.source_node_id = n1.slug
    JOIN nodes n2 ON e.destination_node_id = n2.slug
    WHERE n1.type = 'DocumentChunk' AND n2.type = 'TextDocument'
    AND e.relationship_name = 'is_part_of'
    GROUP BY json_extract(n2.attributes, '$.name')
    ORDER BY COUNT(*) DESC
    LIMIT 10
""")
print(f"\n=== Source documents (top 10) ===")
for r in c.fetchall():
    print(f"  {r[0]}: {r[1]} chunks")

conn.close()
