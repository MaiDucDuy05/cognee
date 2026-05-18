import asyncio
import sys
import re
from uuid import UUID
from cognee.infrastructure.databases.graph import get_graph_engine
from cognee.context_global_variables import set_database_global_context_variables

async def test_traversal():
    dataset_id = UUID('8e906d43-6b3d-57be-85d7-b3f227db633c')
    principal_id = UUID('1933b72b-d86a-44b5-9e46-2e8894c83db6')
    await set_database_global_context_variables(dataset_id, principal_id)
    
    graph_engine = await get_graph_engine()
    
    questions = [
        "Do users U000062 and U000152 share a device or IMEI? Cite the supporting usage records.",
        "Were users U000163 and U000333 co-located at a BTS within 30 minutes? Provide event IDs.",
        "Which evidence shows frequent contact between users U000342 and U000293 during the 30-day window?",
        "Is there an indirect call chain from U000411 to U000191? Identify the intermediary and calls.",
        "Which evidence shows frequent contact between users U000204 and U000480 during the 30-day window?"
    ]
    
    for q_idx, question in enumerate(questions):
        print(f"\n==========================================")
        print(f"QUESTION {q_idx + 1}: {question}")
        print(f"==========================================")
        
        # Extract structured entities
        entities = list(set(re.findall(r'(?:[UuCcDd]\d{4,6})|(?:[Bb][Tt][Ss]\d{4,6})|(?:\+?\d{10,12})', question)))
        print(f"Extracted entities: {entities}")
        
        if not entities:
            print("No entities found.")
            continue
            
        # Build conditions
        conditions = " OR ".join([
            f"lower(n.name) CONTAINS '{e.lower()}'" for e in entities
        ])
        
        # Let's perform 1-hop, 2-hop, 3-hop, and 4-hop lookups to see what links them!
        # First, 1-hop
        print("\n--- 1-Hop Neighbors ---")
        q1 = f"""
        MATCH (n:Node)-[r]-(m:Node)
        WHERE {conditions}
        RETURN DISTINCT n.name, r.relationship_name, m.name, m.type
        LIMIT 10
        """
        rows1 = await graph_engine.query(q1)
        for r in rows1:
            print(f"  {r[0]} --[{r[1]}]-- {r[2]} ({r[3]})")
            
        # Second, 2-hop
        print("\n--- 2-Hop Neighbors ---")
        q2 = f"""
        MATCH (n:Node)-[r1]-(a:Node)-[r2]-(m:Node)
        WHERE {conditions}
        RETURN DISTINCT n.name, r1.relationship_name, a.name, r2.relationship_name, m.name, m.type
        LIMIT 15
        """
        rows2 = await graph_engine.query(q2)
        for r in rows2:
            print(f"  {r[0]} --[{r[1]}]-- {r[2]} --[{r[3]}]-- {r[4]} ({r[5]})")
            
        # Third, 3-hop
        print("\n--- 3-Hop Neighbors ---")
        q3 = f"""
        MATCH (n:Node)-[r1]-(a:Node)-[r2]-(b:Node)-[r3]-(m:Node)
        WHERE {conditions}
        RETURN DISTINCT n.name, r1.relationship_name, a.name, r2.relationship_name, b.name, r3.relationship_name, m.name, m.type
        LIMIT 15
        """
        rows3 = await graph_engine.query(q3)
        for r in rows3:
            print(f"  {r[0]} --[{r[1]}]-- {r[2]} --[{r[3]}]-- {r[4]} --[{r[5]}]-- {r[6]} ({r[7]})")

if __name__ == "__main__":
    asyncio.run(test_traversal())
