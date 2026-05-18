"""
Root cause analysis: the 5-hop Kuzu query returns None (empty) due to 150 seed nodes list being too large
for the parameterized IN $node_ids query. The neighborhood query fails silently.

Let us verify: run the neighborhood query with exactly the seed node for u000062:
- seed: '2ae3f45f-4582-557e-b2f1-0ff26dec2e89' (u000062)
- neighbor through 4 hops to 'd000537'
- actual path: u000062 -> 15550000062 -> DocumentChunk (e4b4dd9f) -> d000537

But wait - u000062 -> 15550000062 is forward edge (registered_phone_number)
DocumentChunk e4b4dd9f -[contains]-> d000537 (forward)
But who links 15550000062 to DocumentChunk? INCOMING edge:
  DocumentChunk 8377edae -[contains]-> 15550000062

So path is: u000062 -> 15550000062 <- 8377edae (DocChunk for phone reg, not D000537 doc)
That DocChunk is about phone registration, NOT device association.

The D000537 DocChunk (e4b4dd9f) contains:
- entity 'user with phone number +15550000062' (id=756b3330) -> used_device -> d000537
- entity '+15550000062' (id=74aa0885)

So the actual chain is:
u000062 (2ae3f45f) is NOT directly connected to '+15550000062' entity (74aa0885)
u000062 (2ae3f45f) -> 15550000062 (Entity, 277efb6e, short form)
'+15550000062' entity (74aa0885, long form with +) is a different node!

So: u000062 -> 15550000062 (short) -- these are DIFFERENT nodes from the D000537 path.
The D000537 path goes through '+15550000062' (long form) and 'user with phone number +15550000062'

Key question: are 15550000062 (277efb6e) and '+15550000062' (74aa0885) connected?
"""
import asyncio
from uuid import UUID
from cognee.infrastructure.databases.graph import get_graph_engine
from cognee.context_global_variables import set_database_global_context_variables

async def check():
    dataset_id = UUID('8e906d43-6b3d-57be-85d7-b3f227db633c')
    principal_id = UUID('1933b72b-d86a-44b5-9e46-2e8894c83db6')
    await set_database_global_context_variables(dataset_id, principal_id)
    graph_engine = await get_graph_engine()
    
    print("=== Check if '15550000062' (277efb6e) and '+15550000062' (74aa0885) are connected ===")
    res = await graph_engine.query("""
        MATCH (a:Node)-[*1..3]-(b:Node)
        WHERE a.id = '277efb6e-f49a-5131-b698-f07757c4809e'
          AND b.id = '74aa0885-b388-53a3-a510-fdb82e10886f'
        RETURN a.name, b.name
        LIMIT 5
    """)
    print(f"  Connection between 15550000062 and +15550000062: {res}")
    
    print("\n=== What nodes point to '+15550000062' (74aa0885) ===")
    res2 = await graph_engine.query("""
        MATCH (n:Node)-[r]->(plus:Node)
        WHERE plus.id = '74aa0885-b388-53a3-a510-fdb82e10886f'
        RETURN n.name, n.type, n.id, r.relationship_name
    """)
    for row in res2:
        print(f"  {row}")
    
    print("\n=== What is the path from 'user with phone number +15550000062' (756b3330) backwards? ===")
    res3 = await graph_engine.query("""
        MATCH (n:Node)-[r]->(uwp:Node)
        WHERE uwp.id = '756b3330-2a33-546e-b44f-9ccbe41e878c'
        RETURN n.name, n.type, n.id, r.relationship_name
        LIMIT 10
    """)
    for row in res3:
        print(f"  {row}")
    
    print("\n=== Is 9f49859e (D000537 doc for U000152) in seed list? ===")
    res4 = await graph_engine.query("""
        MATCH (n:Node)
        WHERE n.id = '9f49859e-1ae7-580d-ae4d-24cc0a79c86f'
        RETURN n.id, n.name, n.type
    """)
    print(f"  {res4}")
    
    # Key: The 9f49859e IS in the seed list (from earlier debug output showing it as seed node)
    # So if D000537 doc for U000152 is a seed, then 1-hop from it reaches d000537!
    print("\n=== 1-hop neighbors of DocumentChunk 9f49859e (D000537 doc for U000152) ===")
    res5 = await graph_engine.query("""
        MATCH (doc:Node)-[r]->(n:Node)
        WHERE doc.id = '9f49859e-1ae7-580d-ae4d-24cc0a79c86f'
        RETURN r.relationship_name, n.name, n.type
        LIMIT 20
    """)
    for row in res5:
        print(f"  {row}")

if __name__ == "__main__":
    asyncio.run(check())
