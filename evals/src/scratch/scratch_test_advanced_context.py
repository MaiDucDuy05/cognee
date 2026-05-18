import asyncio
import sys
import re
from uuid import UUID
from cognee.infrastructure.databases.graph import get_graph_engine
from cognee.context_global_variables import set_database_global_context_variables

async def get_advanced_context(question: str, graph_engine):
    # 1. Regex extraction
    raw_entities = list(set(re.findall(r'(?:[UuCcDd]\d{4,6})|(?:[Bb][Tt][Ss]\d{4,6})|(?:\+?\d{10,12})', question)))
    print(f"Raw entities extracted: {raw_entities}")
    
    # Normalize to lowercase for Kuzu lookup
    entities = {e.lower() for e in raw_entities}
    
    # 2. Find phone numbers associated with user IDs in the query
    additional_entities = set()
    for entity in list(entities):
        if entity.startswith('u') and len(entity) > 1 and entity[1:].isdigit():
            # Query for associated phone number
            q_phone = f"""
            MATCH (u:Node)-[r]-(p:Node)
            WHERE lower(u.name) CONTAINS '{entity}' AND (lower(r.relationship_name) CONTAINS 'phone' OR lower(r.relationship_name) CONTAINS 'register')
            RETURN DISTINCT p.name
            """
            rows = await graph_engine.query(q_phone)
            for row in rows:
                if row[0]:
                    phone = row[0].strip().lower()
                    additional_entities.add(phone)
                    if phone.startswith('+'):
                        additional_entities.add(phone[1:])
                    else:
                        additional_entities.add('+' + phone)
                        
    entities.update(additional_entities)
    print(f"Expanded entities (including phones): {list(entities)}")
    
    # 3. Retrieve all DocumentChunks connected to these entities (up to 2 hops)
    conditions = " OR ".join([f"lower(n.name) CONTAINS '{e}'" for e in entities])
    
    # We query for DocumentChunks directly containing or connected to these entities
    q_chunks = f"""
    MATCH (n:Node)-[*0..2]-(m:Node)
    WHERE ({conditions}) AND m.type = 'DocumentChunk'
    RETURN DISTINCT m.name
    LIMIT 30
    """
    chunk_rows = await graph_engine.query(q_chunks)
    
    evidence_sentences = []
    for row in chunk_rows:
        if row[0]:
            evidence_sentences.append(row[0].strip())
            
    # Also retrieve direct Entity-to-Entity triplets for extra structural facts
    q_triplets = f"""
    MATCH (n:Node)-[r]-(m:Node)
    WHERE ({conditions}) AND n.type = 'Entity' AND m.type = 'Entity'
    RETURN DISTINCT n.name, r.relationship_name, m.name
    LIMIT 20
    """
    triplet_rows = await graph_engine.query(q_triplets)
    for row in triplet_rows:
        if row[0] and row[1] and row[2] and row[0] != row[2]:
            evidence_sentences.append(f"Entity {row[0]} has relationship '{row[1]}' with Entity {row[2]}")
            
    # Remove duplicate/empty items
    evidence_sentences = list(set([s for s in evidence_sentences if s]))
    
    print(f"Retrieved {len(evidence_sentences)} evidence sentences.")
    return evidence_sentences

async def run():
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
        evidence = await get_advanced_context(question, graph_engine)
        for s in evidence[:8]:
            print(f"  * {s}")

if __name__ == "__main__":
    asyncio.run(run())
