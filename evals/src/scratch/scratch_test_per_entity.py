import asyncio
import sys
import re
from uuid import UUID
from cognee.infrastructure.databases.graph import get_graph_engine
from cognee.context_global_variables import set_database_global_context_variables
from cognee.modules.retrieval.utils.completion import generate_completion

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
            try:
                rows = await graph_engine.query(q_phone)
                if rows:
                    for row in rows:
                        if row[0]:
                            phone = row[0].strip()
                            # Filter out non-phone nodes like dates or registered_since values
                            digits_only = re.sub(r'\D', '', phone)
                            if len(digits_only) >= 9 and digits_only.isdigit():
                                phone_lower = phone.lower()
                                additional_entities.add(phone_lower)
                                if phone_lower.startswith('+'):
                                    additional_entities.add(phone_lower[1:])
                                else:
                                    additional_entities.add('+' + phone_lower)
            except Exception as e:
                print(f"Error checking phone for {entity}: {e}")
                        
    entities.update(additional_entities)
    print(f"Expanded entities (including phones): {list(entities)}")
    
    evidence_sentences = []
    
    # 3. Retrieve chunks for each entity individually to avoid starvation
    for entity in entities:
        # 1-hop chunks
        q_chunks_1 = f"""
        MATCH (n:Node)-[r]-(m:Node)
        WHERE lower(n.name) CONTAINS '{entity}' AND m.type = 'DocumentChunk'
        RETURN DISTINCT m.name
        LIMIT 10
        """
        try:
            rows = await graph_engine.query(q_chunks_1)
            if rows:
                for r in rows:
                    if r[0]:
                        evidence_sentences.append(r[0].strip())
        except Exception as e:
            print(f"Error querying 1-hop chunks for {entity}: {e}")
                
        # 2-hop chunks
        q_chunks_2 = f"""
        MATCH (n:Node)-[r1]-(a:Node)-[r2]-(m:Node)
        WHERE lower(n.name) CONTAINS '{entity}' AND m.type = 'DocumentChunk'
        RETURN DISTINCT m.name
        LIMIT 10
        """
        try:
            rows = await graph_engine.query(q_chunks_2)
            if rows:
                for r in rows:
                    if r[0]:
                        evidence_sentences.append(r[0].strip())
        except Exception as e:
            print(f"Error querying 2-hop chunks for {entity}: {e}")
                
        # Direct triplets
        q_triplets = f"""
        MATCH (n:Node)-[r]-(m:Node)
        WHERE lower(n.name) CONTAINS '{entity}' AND n.type = 'Entity' AND m.type = 'Entity'
        RETURN DISTINCT n.name, r.relationship_name, m.name
        LIMIT 10
        """
        try:
            rows = await graph_engine.query(q_triplets)
            if rows:
                for r in rows:
                    if r[0] and r[1] and r[2] and r[0] != r[2]:
                        evidence_sentences.append(f"Entity {r[0]} has relationship '{r[1]}' with Entity {r[2]}")
        except Exception as e:
            print(f"Error querying triplets for {entity}: {e}")
                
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
        "Which evidence shows frequent contact between users U000204 and U000480 during the 30-day window?"
    ]
    
    for q_idx, question in enumerate(questions):
        print(f"\n==========================================")
        print(f"QUESTION {q_idx + 1}: {question}")
        print(f"==========================================")
        evidence = await get_advanced_context(question, graph_engine)
        context_str = "\n".join(evidence)
        
        answer = await generate_completion(
            query = question,
            context = context_str,
            user_prompt_path = "graph_context_for_question.txt",
            system_prompt_path = "answer_telecom_benchmark.txt",
        )
        print(f"ANSWER:\n{answer}")

if __name__ == "__main__":
    asyncio.run(run())
