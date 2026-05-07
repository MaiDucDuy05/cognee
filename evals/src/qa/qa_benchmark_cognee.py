import asyncio
import os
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

    async def load_corpus_to_rag(self) -> None:
        """Load corpus data into Cognee using either batch or bulk mode."""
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
        print(f"Building corpus using eval framework with {len(self.corpus)} documents...")
        self.corpus_builder.raw_corpus = self.corpus
        self.corpus_builder.questions = self.qa_pairs
        await self.corpus_builder.run_cognee(chunk_size=self.config.chunk_size)
        print("Corpus building completed using eval framework")

    async def query_rag(self, question: str) -> str:
        """Query Cognee using eval framework's retriever."""
        # Fixed: Lazy initialization of retriever to avoid file locks during the build phase
        if not self.retriever:
            print(f"Initializing {self.config.qa_engine} retriever...")
            self.retriever = retriever_options[self.config.qa_engine](
                top_k=self.config.top_k, system_prompt_path=self.config.system_prompt_path
            )

        try:
            # Get completion (retriever handles context internally)
            search_results = await self.retriever.get_completion(question)

            # Return the first result (main answer)
            if search_results and len(search_results) > 0:
                return str(search_results[0])
            else:
                return "No relevant information found."

        except Exception as e:
            # Fixed: Log error separately and return None to avoid metric pollution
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
