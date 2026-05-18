import asyncio
import os
from dataclasses import dataclass
from typing import Any

from dotenv import load_dotenv

import functools
from lightrag import LightRAG, QueryParam
from lightrag.llm.openai import openai_complete_if_cache, openai_embed
from lightrag.kg.shared_storage import initialize_pipeline_status
from lightrag.utils import setup_logger, EmbeddingFunc
from .qa_benchmark_base import QABenchmarkRAG, QABenchmarkConfig

load_dotenv()
setup_logger("lightrag", level="INFO")


@dataclass
class LightRAGConfig(QABenchmarkConfig):
    """Configuration for LightRAG QA benchmark."""

    # Storage parameters
    working_dir: str = "./lightrag_storage"

    # Query parameters
    query_mode: str = "hybrid"  # "naive", "local", "global", "hybrid"

    # Default results file
    results_file: str = "telecom_qa_lightrag_results.json"


class QABenchmarkLightRAG(QABenchmarkRAG):
    """LightRAG implementation of QA benchmark."""

    def __init__(self, corpus, qa_pairs, config: LightRAGConfig):
        super().__init__(corpus, qa_pairs, config)
        self.config: LightRAGConfig = config

        # Ensure working directory exists
        if not os.path.exists(self.config.working_dir):
            os.makedirs(self.config.working_dir)

    async def initialize_rag(self) -> Any:
        """Initialize LightRAG with storage and pipeline setup."""

        async def llm_model_func(prompt, **kwargs):
            model = os.getenv("LLM_MODEL", "gpt-4o")
            endpoint = os.getenv("LLM_ENDPOINT")
            print(f"DEBUG: LLM Call to {model} at {endpoint}")
            return await openai_complete_if_cache(
                model,
                prompt,
                base_url = endpoint,
                api_key = os.getenv("LLM_API_KEY"),
                **kwargs
            )

        async def embedding_func(texts, **kwargs):
            model = os.getenv("EMBEDDING_MODEL", "multilingual-e5-large")
            endpoint = os.getenv("EMBEDDING_ENDPOINT")
            print(f"DEBUG: Embedding Call to {model} at {endpoint}")
            # Use .func to bypass the default 1536 dimension check of openai_embed
            return await openai_embed.func(
                texts,
                model = model,
                base_url = endpoint,
                api_key = os.getenv("EMBEDDING_API_KEY"),
                **kwargs
            )

        print(f"DEBUG: LLM_MODEL={os.getenv('LLM_MODEL')}")
        print(f"DEBUG: EMBEDDING_MODEL={os.getenv('EMBEDDING_MODEL')}")
        print(f"DEBUG: EMBEDDING_DIMENSIONS={os.getenv('EMBEDDING_DIMENSIONS')}")

        embedding_func_obj = EmbeddingFunc(
            embedding_dim = 1024, # Hardcode to 1024 for e5-large
            func = embedding_func,
            model_name = os.getenv("EMBEDDING_MODEL", "multilingual-e5-large")
        )

        lightrag = LightRAG(
            working_dir = self.config.working_dir,
            embedding_func = embedding_func_obj,
            llm_model_func = llm_model_func,
            llm_model_max_async = 2, # Reduce from 4 to 2
            embedding_func_max_async = 4, # Reduce from 8 to 4
        )

        await lightrag.initialize_storages()
        await initialize_pipeline_status()

        return lightrag

    async def cleanup_rag(self) -> None:
        """Clean up LightRAG storages."""
        if self.rag_client:
            await self.rag_client.finalize_storages()

    async def insert_document(self, document: str, document_id: int) -> None:
        """Insert document into LightRAG."""
        await self.rag_client.ainsert([document])

    async def query_rag(self, question: str) -> str:
        """Query LightRAG and return the answer."""
        result = await self.rag_client.aquery(
            question, param=QueryParam(mode=self.config.query_mode)
        )
        return result

    @property
    def system_name(self) -> str:
        """Return system name."""
        return "LightRAG"


if __name__ == "__main__":
    # Example usage
    config = LightRAGConfig(
        corpus_limit=5,  # Small test
        qa_limit=3,
        query_mode="hybrid",
        print_results=True,
    )

    benchmark = QABenchmarkLightRAG.from_jsons(
        corpus_file="telecom_corpus.json",
        qa_pairs_file="telecom_qa_pairs.json",
        config=config,
    )

    results = benchmark.run()
