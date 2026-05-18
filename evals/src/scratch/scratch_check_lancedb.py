import lancedb
import os

def check_lancedb():
    db_path = r"E:\project\GraphRAG\cognee-project\cognee\cognee\.cognee_system\databases\cognee.lancedb"
    if not os.path.exists(db_path):
        print(f"Path does not exist: {db_path}")
        return
    
    db = lancedb.connect(db_path)
    print("Tables in LanceDB:")
    table_names = db.table_names()
    print(table_names)
    
    for name in table_names:
        tbl = db.open_table(name)
        count = len(tbl)
        print(f"Table: {name}, Count: {count}")
        # Print a few records
        df = tbl.head(5).to_pandas()
        print(df[["id", "text"]] if "text" in df.columns else df.head(2))
        print("-" * 50)

if __name__ == "__main__":
    check_lancedb()
