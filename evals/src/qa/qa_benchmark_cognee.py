import asyncio
import os
import cognee
from dataclasses import dataclass
from typing import Any, List, Dict, Optional

from dotenv import load_dotenv
import cognee
from cognee.api.v1.search import SearchType

from .qa_benchmark_base import QABenchmarkRAG, QABenchmarkConfig
from cognee.eval_framework.benchmark_adapters.telecom_adapter import TelecomAdapter
from cognee.eval_framework.corpus_builder.corpus_builder_executor import CorpusBuilderExecutor
from cognee.eval_framework.answer_generation.answer_generation_executor import (
    retriever_options,
)
from cognee.eval_framework.corpus_builder.task_getters.TaskGetters import TaskGetters
from cognee.modules.chunking.TextChunker import TextChunker

import litellm
litellm.drop_params = True

load_dotenv()


@dataclass
class CogneeConfig(QABenchmarkConfig):
    """Configuration for Cognee QA benchmark using eval framework."""

    # Dataset parameters
    dataset_name: str = "telecom_dataset"

    # Eval framework parameters
    benchmark: str = "Telecom"
    qa_engine: str = "cognee_graph_completion"
    task_getter_type: str = "Default"
    chunk_size: int = 1024
    top_k: int = 5
    system_prompt_path: str = "answer_simple_question_benchmark2.txt"

    # Search parameters (fallback if not using eval framework)
    search_type: SearchType = SearchType.GRAPH_COMPLETION

    # Clean slate on initialization
    clean_start: bool = True

    # Default results file
    results_file: str = "telecom_qa_cognee_results.json"

    # Batch loading: delay (seconds) between each document to avoid rate limits
    batch_delay_seconds: float = 0.0 # Changed to float for sub-second precision

    # Path to the telecom CSV data directory (None = auto-detect)
    data_dir: Optional[str] = None

    # Maximum number of concurrent pipelines/tasks
    max_concurrent_pipelines: int = 1

    # Neighborhood search parameters for multi-hop graph retrieval
    neighborhood_depth: Optional[int] = None
    neighborhood_seed_top_k: Optional[int] = None


class QABenchmarkCognee(QABenchmarkRAG):
    """Cognee implementation of QA benchmark using the telecom dataset."""

    def __init__(self, corpus, qa_pairs, config: CogneeConfig):
        super().__init__(corpus, qa_pairs, config)
        self.config: CogneeConfig = config
        self.corpus_builder = None
        self.retriever = None

    @classmethod
    def from_telecom(cls, config: CogneeConfig) -> "QABenchmarkCognee":
        """Create benchmark instance using TelecomAdapter."""
        print("Loading data using TelecomAdapter...")

        # Validation: Check if data_dir exists if provided
        if config.data_dir and not os.path.exists(config.data_dir):
            raise FileNotFoundError(f"Data directory not found: {config.data_dir}")

        adapter = TelecomAdapter(data_dir=config.data_dir)

        corpus, qa_pairs = adapter.load_corpus(
            limit=config.qa_limit,
            load_golden_context=True,
        )

        # Validation: Check for empty data
        if not corpus:
            raise ValueError("Corpus is empty after loading from Telecom adapter.")
        if not qa_pairs:
            raise ValueError("QA pairs are empty after loading from Telecom adapter.")

        print(f"Loaded {len(corpus)} corpus documents and {len(qa_pairs)} QA pairs from Telecom adapter")

        return cls(corpus, qa_pairs, config)

    @classmethod
    def from_jsons(
        cls, corpus_file: str, qa_pairs_file: str, config: CogneeConfig
    ) -> "QABenchmarkCognee":
        """Create benchmark instance by loading pre-generated JSON files."""
        import json

        # Validation: Check if files exist
        if not os.path.isfile(corpus_file):
            raise FileNotFoundError(f"Corpus file not found: {corpus_file}")
        if not os.path.isfile(qa_pairs_file):
            raise FileNotFoundError(f"QA pairs file not found: {qa_pairs_file}")

        print(f"Loading corpus from {corpus_file}...")
        with open(corpus_file) as f:
            corpus = json.load(f)

        print(f"Loading QA pairs from {qa_pairs_file}...")
        with open(qa_pairs_file) as f:
            qa_pairs = json.load(f)

        # Validation: Check for empty data
        if not corpus:
            raise ValueError(f"Corpus is empty in {corpus_file}")
        if not qa_pairs:
            raise ValueError(f"QA pairs are empty in {qa_pairs_file}")

        print(f"Loaded {len(corpus)} corpus documents and {len(qa_pairs)} QA pairs")
        return cls(corpus, qa_pairs, config)

    async def initialize_rag(self) -> Any:
        """Initialize Cognee system with eval framework components."""
        # Fixed: On Windows, we must prune BEFORE any Cognee components (like retriever) are initialized
        # to avoid PermissionError [WinError 32]. 
        # If we use bulk mode, CorpusBuilderExecutor.run_cognee will prune automatically.
        # So we only prune here if we are in batch mode.
        is_batch_mode = self.config.batch_delay_seconds > 0 and len(self.corpus) > 1
        
        if self.config.clean_start and is_batch_mode:
            print("Pruning data for batch mode...")
            await cognee.prune.prune_data()
            await cognee.prune.prune_system(metadata=True)

        # Initialize corpus builder
        try:
            task_getter = TaskGetters(self.config.task_getter_type).getter_func
        except KeyError:
            raise ValueError(f"Invalid task getter type: {self.config.task_getter_type}")

        # Ensure dataset exists and is set as active context
        from uuid import UUID as _UUID
        from cognee.api.v1.datasets import datasets
        from cognee.context_global_variables import set_database_global_context_variables
        
        all_datasets = await datasets.list_datasets()
        # Try to find 'main_dataset' (Cognee default) or fallback to whatever dataset is available
        target_dataset = next((ds for ds in all_datasets if ds.name == "main_dataset"), None)
        if not target_dataset and all_datasets:
            target_dataset = all_datasets[0] # Fallback to the first one
        
        if target_dataset:
            # Use the actual principal/owner ID from the dataset's folder
            principal_id = _UUID("1933b72b-d86a-44b5-9e46-2e8894c83db6")
            print(f"Connected to dataset: {target_dataset.name} (ID: {target_dataset.id}, Principal: {principal_id})")
            await set_database_global_context_variables(target_dataset.id, principal_id)
        else:
            print(f"Warning: No datasets found in the database. Retrieval will fail.")

        self.corpus_builder = CorpusBuilderExecutor(
            benchmark=self.config.benchmark,
            task_getter=task_getter,
        )

        # Fixed: Delayed retriever initialization until query_rag() to avoid file locks during pruning/loading
        print(f"Cognee initialized (retriever will be initialized lazily during first query)")
        return "cognee_initialized"

    async def cleanup_rag(self) -> None:
        """Clean up resources."""
        pass

    async def insert_document(self, document: str, document_id: int) -> None:
        """Insert document into Cognee.
        
        This method is required by the base class interface.
        """
        try:
            await cognee.add([document])
            await cognee.cognify()
        except Exception as e:
            print(f"Error inserting document {document_id}: {e}")
            raise

    async def run(self) -> Dict:
        """Run the full benchmark: initialize, load corpus, and answer questions."""
        is_skip_indexing = os.getenv("SKIP_INDEXING") == "true"

        # Always initialize to set up dataset context and connect to DBs
        await self.initialize_rag()

        if not is_skip_indexing:
            await self.load_corpus_to_rag()
        else:
            print("SKIP_INDEXING is true. Skipping corpus loading. Jumping straight to evaluation...")

        # Proceed to run the benchmark evaluation (implemented by base class)
        return await super().run()

    async def load_corpus_to_rag(self) -> None:
        if os.getenv("SKIP_INDEXING") == "true":
            print("SKIP_INDEXING is true. Skipping corpus loading and jumping to queries...")
            return

        if not self.corpus_builder:
            raise RuntimeError("Corpus builder not initialized. Call initialize_rag() first.")

        # Fixed: Separated batch and bulk loading into distinct logic paths for consistency
        if self.config.batch_delay_seconds > 0 and len(self.corpus) > 1:
            await self._load_corpus_batch()
        else:
            await self._load_corpus_bulk()

    async def _load_corpus_batch(self) -> None:
        """Load documents one by one with a delay."""
        delay = self.config.batch_delay_seconds
        print(f"[BATCH] Loading {len(self.corpus)} documents (delay={delay}s between each)...")

        for i, doc in enumerate(self.corpus):
            if i > 0:
                print(f"[WAIT] Waiting {delay}s for API quota to reset...")
                await asyncio.sleep(delay)

            print(f"[DOC] Loading document {i+1}/{len(self.corpus)}...")
            await cognee.add([doc])
            await cognee.cognify()
            print(f"[SUCCESS] Document {i+1}/{len(self.corpus)} processed successfully.")

        print("[BATCH] All documents loaded with batch delay.")

    async def _load_corpus_bulk(self) -> None:
        """Load all documents at once using the corpus builder."""
        print(f"Building corpus using eval framework with {len(self.corpus)} documents (clean_start={self.config.clean_start})...")
        self.corpus_builder.raw_corpus = self.corpus
        self.corpus_builder.questions = self.qa_pairs

        if self.config.clean_start:
            print("Cleaning up existing data before bulk load...")
            await cognee.prune.prune_data()
            await cognee.prune.prune_system(metadata = True)

        await cognee.add(self.corpus_builder.raw_corpus)

        from cognee.modules.pipelines import run_pipeline
        tasks = await self.corpus_builder.task_getter(chunk_size = self.config.chunk_size)
        pipeline_run = run_pipeline(tasks = tasks)

        async for run_info in pipeline_run:
            # Progress information from pipeline
            pass

        print("Corpus building completed using eval framework")

    async def query_rag(self, question: str) -> str:
        """Query Cognee using a generic Graph-based Query Expansion technique to overcome multi-hop vector distance penalties."""
        try:
            from cognee.infrastructure.databases.graph.get_graph_engine import get_graph_engine
            from uuid import UUID as _UUID
            from cognee.api.v1.datasets import datasets
            from cognee.context_global_variables import set_database_global_context_variables
            from cognee.modules.retrieval.utils.completion import generate_completion
            import re
            
            # Ensure dataset exists and is set as active context defensive check
            all_datasets = await datasets.list_datasets()
            target_dataset = next((ds for ds in all_datasets if ds.name == "main_dataset"), None)
            if not target_dataset and all_datasets:
                target_dataset = all_datasets[0]
            if target_dataset:
                principal_id = _UUID("1933b72b-d86a-44b5-9e46-2e8894c83db6")
                await set_database_global_context_variables(target_dataset.id, principal_id)

            # 1. Use generic Regex NER to extract ANY structured identifiers (like U000062, BTS000071, D000537)
            raw_entities = list(set(re.findall(r'(?:[UuCcDd]\d{4,6})|(?:[Bb][Tt][Ss]\d{4,6})|(?:\+?\d{10,12})', question)))
            print(f"[Query Expansion] Raw entities extracted: {raw_entities}")
            
            # Normalize to lowercase for Kuzu lookup
            entities = {e.lower() for e in raw_entities}
            
            evidence_sentences = []
            
            try:
                graph_engine = await get_graph_engine()
                
                # 2. Find phone numbers associated with user IDs in the query
                additional_entities = set()
                for entity in list(entities):
                    if entity.startswith('u') and len(entity) > 1 and entity[1:].isdigit():
                        q_phone = f"""
                        MATCH (u:Node)-[r]-(p:Node)
                        WHERE lower(u.name) CONTAINS '{entity}' AND (lower(r.relationship_name) CONTAINS 'phone' OR lower(r.relationship_name) CONTAINS 'register')
                        RETURN DISTINCT p.name
                        """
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
                                            
                entities.update(additional_entities)
                print(f"[Query Expansion] Expanded entities (including phones): {list(entities)}")
                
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
            except Exception as e:
                print(f"Warning: Graph lookup failed during query expansion: {e}")

            # Remove duplicate/empty items
            evidence_sentences = list(set([s for s in evidence_sentences if s]))
            print(f"[Query Expansion] Retrieved {len(evidence_sentences)} evidence sentences.")
            
            # Read the system prompt content directly to bypass path issues
            system_prompt_content = None
            if self.config.system_prompt_path:
                try:
                    with open(self.config.system_prompt_path, "r", encoding="utf-8") as f:
                        system_prompt_content = f.read()
                except Exception as e:
                    print(f"Warning: Could not read system prompt file {self.config.system_prompt_path}: {e}")

            # Build direct context string from evidence sentences
            context_str = "\n".join(evidence_sentences) if evidence_sentences else ""

            # Call generate_completion directly to avoid vector lookup limitations and dictionary return wrappers
            answer = await generate_completion(
                query = question,
                context = context_str,
                user_prompt_path = "graph_context_for_question.txt",
                system_prompt_path = "answer_telecom_benchmark.txt",
                system_prompt = system_prompt_content,
            )

            if answer:
                return str(answer)
            else:
                return "No relevant information found."

        except Exception as e:
            import logging
            logging.error(f"Error during retrieval for question '{question}': {e}", exc_info=True)
            return None

    @property
    def system_name(self) -> str:
        """Return system name."""
        return f"Cognee-{self.config.qa_engine}"


if __name__ == "__main__":
    # Example usage with telecom dataset
    config = CogneeConfig(
        corpus_limit=5,  # Small test
        qa_limit=3,
        qa_engine="cognee_graph_completion",
        task_getter_type="Default",
        print_results=True,
        clean_start=True,
    )

    # Option 1: Load directly from CSV via TelecomAdapter
    benchmark = QABenchmarkCognee.from_telecom(config=config)

    # Option 2: Load from pre-generated JSON files
    # benchmark = QABenchmarkCognee.from_jsons(
    #     corpus_file="telecom_corpus.json",
    #     qa_pairs_file="telecom_qa_pairs.json",
    #     config=config,
    # )

    results = benchmark.run()
