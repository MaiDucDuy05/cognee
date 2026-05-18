import lancedb
import os

def check():
    db_path = r"E:\project\GraphRAG\cognee-project\cognee\cognee\.cognee_system\databases\cognee.lancedb"
    db = lancedb.connect(db_path)
    tbl = db.open_table("Entity_name")
    
    df = tbl.to_pandas()
    
    print("Checking Entity_name entries in LanceDB:")
    print("Total rows:", len(df))
    
    # Check for 'u000062' or 'U000062' in payload
    import json
    
    matches = []
    for idx, row in df.iterrows():
        payload_str = row["payload"]
        if isinstance(payload_str, str):
            try:
                payload = json.loads(payload_str)
            except:
                payload = {}
        elif isinstance(payload_str, dict):
            payload = payload_str
        else:
            payload = {}
            
        name = payload.get("name", "")
        if "000062" in str(name) or "000152" in str(name) or "000537" in str(name):
            matches.append((row["id"], name, payload.get("type", "")))
            
    print(f"Found {len(matches)} matching entities in LanceDB:")
    for m in matches[:10]:
        print(m)

if __name__ == "__main__":
    check()
