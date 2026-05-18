import asyncio
import sys
from uuid import UUID

from cognee.infrastructure.databases.vector import get_vector_engine
from cognee.context_global_variables import set_database_global_context_variables

async def debug_full_context():
    dataset_id = UUID('8e906d43-6b3d-57be-85d7-b3f227db633c')
    principal_id = UUID('1933b72b-d86a-44b5-9e46-2e8894c83db6')
    await set_database_global_context_variables(dataset_id, principal_id)
    
    vector_engine = get_vector_engine()

    # Check what collections exist
    print("\n=== Checking available LanceDB collections/tables ===")
    try:
        import lancedb
        db = lancedb.connect(vector_engine.db_path)
        tables = db.table_names()
        print(f"Available tables: {tables}")
    except Exception as e:
        print(f"Error connecting to LanceDB directly: {e}")

    # Now search in DocumentChunk_text collection
    print("\n=== Search in DocumentChunk_text for 'D000537' ===")
    try:
        res = await vector_engine.search(
            collection_name="DocumentChunk_text",
            query_text="User with phone number identified using hardware device D000537",
            limit=10,
            include_payload=True
        )
        for r in res:
            print(f"Score: {r.score:.4f}, Text: {str(r.payload.get('text', ''))[:120]}")
    except Exception as e:
        print(f"Error searching DocumentChunk_text: {e}")
    
    # Search for the device-user association in Entity_name
    print("\n=== Search in Entity_name for 'user with phone number' ===")
    try:
        res = await vector_engine.search(
            collection_name="Entity_name",
            query_text="user with phone number +15550000062",
            limit=10,
            include_payload=True
        )
        for r in res:
            print(f"Score: {r.score:.4f}, text: {r.payload.get('text', '')}")
    except Exception as e:
        print(f"Error: {e}")
        
    # Check if 'user with phone number +15550000062' is indexed
    print("\n=== Search for '+15550000062' in Entity_name ===")
    try:
        res = await vector_engine.search(
            collection_name="Entity_name",
            query_text="+15550000062",
            limit=10,
            include_payload=True
        )
        for r in res:
            print(f"Score: {r.score:.4f}, text: {r.payload.get('text', '')}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(debug_full_context())
