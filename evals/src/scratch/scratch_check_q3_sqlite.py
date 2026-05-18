"""Check distinct relationship types connected to U000342."""
import sqlite3, json

DB = r"E:\project\GraphRAG\cognee-project\cognee\cognee\.cognee_system\databases\cognee_db"
conn = sqlite3.connect(DB)
c = conn.cursor()

# Get unique edge types for U000342
patt = "%U000342%"
c.execute("SELECT slug FROM nodes WHERE attributes LIKE ?", (patt,))
slugs = [r[0] for r in c.fetchall()]
print(f"U000342 has {len(slugs)} node entries")

if slugs:
    ph = ",".join(["?"] * len(slugs))
    # Get DISTINCT relationship types
    c.execute(f"""
        SELECT DISTINCT e.relationship_name, n2.type, json_extract(n2.attributes, '$.name')
        FROM edges e
        LEFT JOIN nodes n2 ON e.destination_node_id = n2.slug
        WHERE e.source_node_id IN ({ph})
        LIMIT 50
    """, slugs)
    print("\nU000342 OUTGOING distinct edges:")
    for r in c.fetchall():
        print(f"  --[{r[0][:60]}]--> ({r[1]}) {r[2]}")

    c.execute(f"""
        SELECT DISTINCT e.relationship_name, n1.type, json_extract(n1.attributes, '$.name')
        FROM edges e
        LEFT JOIN nodes n1 ON e.source_node_id = n1.slug
        WHERE e.destination_node_id IN ({ph})
        LIMIT 50
    """, slugs)
    print("\nU000342 INCOMING distinct edges:")
    for r in c.fetchall():
        print(f"  ({r[1]}) {r[2]} --[{r[0][:60]}]-->")

# Check if there's ANY edge path between U000342 and U000293
patt2 = "%U000293%"
c.execute("SELECT slug FROM nodes WHERE attributes LIKE ?", (patt2,))
slugs2 = [r[0] for r in c.fetchall()]
print(f"\nU000293 has {len(slugs2)} node entries")

# Check for DIRECT edges between them
if slugs and slugs2:
    ph1 = ",".join(["?"] * len(slugs))
    ph2 = ",".join(["?"] * len(slugs2))
    c.execute(f"""
        SELECT e.relationship_name, n1.type, json_extract(n1.attributes, '$.name'),
               n2.type, json_extract(n2.attributes, '$.name')
        FROM edges e
        LEFT JOIN nodes n1 ON e.source_node_id = n1.slug
        LEFT JOIN nodes n2 ON e.destination_node_id = n2.slug
        WHERE (e.source_node_id IN ({ph1}) AND e.destination_node_id IN ({ph2}))
           OR (e.source_node_id IN ({ph2}) AND e.destination_node_id IN ({ph1}))
    """, slugs + slugs2 + slugs2 + slugs)
    direct = c.fetchall()
    print(f"\nDIRECT edges between U000342 <-> U000293: {len(direct)}")
    for e in direct:
        print(f"  ({e[1]}) {e[2]} --[{e[0][:60]}]--> ({e[3]}) {e[4]}")

# Check for edges involving their PHONE numbers
for phone in ["15550000342", "15550000293"]:
    patt = f"%{phone}%"
    c.execute("SELECT slug FROM nodes WHERE attributes LIKE ? AND type='Entity'", (patt,))
    phone_slugs = [r[0] for r in c.fetchall()]
    if phone_slugs:
        ph = ",".join(["?"] * len(phone_slugs))
        c.execute(f"""
            SELECT DISTINCT e.relationship_name, n2.type, json_extract(n2.attributes, '$.name')
            FROM edges e
            LEFT JOIN nodes n2 ON e.destination_node_id = n2.slug
            WHERE e.source_node_id IN ({ph})
        """, phone_slugs)
        print(f"\nPhone {phone} Entity OUTGOING edges:")
        for r in c.fetchall():
            print(f"  --[{r[0][:60]}]--> ({r[1]}) {r[2]}")
        
        c.execute(f"""
            SELECT DISTINCT e.relationship_name, n1.type, json_extract(n1.attributes, '$.name')
            FROM edges e
            LEFT JOIN nodes n1 ON e.source_node_id = n1.slug
            WHERE e.destination_node_id IN ({ph})
        """, phone_slugs)
        print(f"Phone {phone} Entity INCOMING edges:")
        for r in c.fetchall():
            print(f"  ({r[1]}) {r[2]} --[{r[0][:60]}]-->")

conn.close()
