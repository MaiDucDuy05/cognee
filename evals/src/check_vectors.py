import asyncio
import cognee
import os
from cognee.infrastructure.databases.vector import get_vector_engine

async def check():
    # Force set system path to make sure it looks in the right place
    cognee_path = r"E:\project\GraphRAG\cognee-project\cognee\cognee\.cognee_system"
    os.environ["COGNEE_SYSTEM_PATH"] = cognee_path
    
    vector_engine = get_vector_engine()
    connection = await vector_engine.get_connection()
    collections = await connection.table_names()
    print(f"Found {len(collections)} collections:")
    for c in collections:
        print(f" - {c}")

if __name__ == "__main__":
    asyncio.run(check())
