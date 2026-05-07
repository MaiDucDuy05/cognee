import csv
import os
import random
from pathlib import Path
from typing import Optional, Any, List, Union, Tuple

from cognee.eval_framework.benchmark_adapters.base_benchmark_adapter import BaseBenchmarkAdapter
from cognee.shared.logging_utils import get_logger

logger = get_logger()

# Default data directory: cognee/data/ (relative to the project root)
_DEFAULT_DATA_DIR = Path(__file__).resolve().parents[3] / "data"

# CSV files that form the telecom corpus
_CORPUS_CSV_FILES = [
    "users.csv",
    "phone_numbers.csv",
    "devices.csv",
    "sim_device_usage.csv",
    "bts_stations.csv",
    "call_logs.csv",
    "location_events.csv",
    "wifi_events.csv",
    "relationships.csv",
    "ground_truth_relationships.csv",
]

_TEST_QUERIES_FILE = "test_queries.csv"


class TelecomAdapter(BaseBenchmarkAdapter):
    """Benchmark adapter for the synthetic telecom investigation dataset.

    Loads CSV files from *data_dir* as corpus documents and
    ``test_queries.csv`` as question/answer pairs.
    """

    def __init__(self, data_dir: Optional[str] = None):
        super().__init__()
        self.data_dir = Path(data_dir) if data_dir else _DEFAULT_DATA_DIR
        self.metadata_field_name = "difficulty"

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _read_csv(filepath: Path) -> List[dict]:
        """Read a CSV file and return a list of row dicts."""
        with open(filepath, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            return list(reader)

    @staticmethod
    def _rows_to_text(filename: str, rows: List[dict], max_rows: Optional[int] = None) -> str:
        """Convert CSV rows into a single text document for RAG ingestion.

        The output is a human-readable, structured representation of the
        table so that the RAG system can chunk and embed it effectively.
        """
        if not rows:
            return ""

        if max_rows is not None:
            rows = rows[:max_rows]

        header = f"=== {filename} ({len(rows)} records) ===\n"
        lines = []
        for row in rows:
            parts = [f"{k}={v}" for k, v in row.items() if v]
            lines.append(" | ".join(parts))
        return header + "\n".join(lines)

    # ------------------------------------------------------------------
    # Public API (BaseBenchmarkAdapter)
    # ------------------------------------------------------------------

    def load_corpus(
        self,
        limit: Optional[int] = None,
        seed: int = 42,
        load_golden_context: bool = False,
        instance_filter: Optional[Union[str, List[str], List[int]]] = None,
    ) -> Tuple[List[str], List[dict[str, Any]]]:
        """Load the telecom corpus and test queries.

        Parameters
        ----------
        limit : int, optional
            Maximum number of QA pairs to return.
        seed : int
            Random seed used when *limit* is set and sampling is needed.
        load_golden_context : bool
            If ``True``, attach relevant evidence rows as ``golden_context``
            in each QA pair.
        instance_filter : optional
            Filter by ``query_id`` values (list of strings) or by integer
            indices, or a path to a JSON file containing such a list.

        Returns
        -------
        corpus_list : list[str]
            One text document per CSV file, suitable for RAG ingestion.
        qa_pairs : list[dict]
            Question / expected-answer pairs from ``test_queries.csv``.
        """
        # --- Build corpus documents (one per CSV) ---
        corpus_list: List[str] = []
        csv_data: dict[str, List[dict]] = {}  # keep for golden_context lookup

        for csv_name in _CORPUS_CSV_FILES:
            csv_path = self.data_dir / csv_name
            if not csv_path.exists():
                logger.warning(f"Corpus CSV not found, skipping: {csv_path}")
                continue
            rows = self._read_csv(csv_path)
            csv_data[csv_name] = rows
            doc_text = self._rows_to_text(csv_name, rows)
            if doc_text:
                corpus_list.append(doc_text)

        logger.info(
            f"Loaded {len(corpus_list)} corpus documents from {self.data_dir}"
        )

        # --- Load test queries ---
        queries_path = self.data_dir / _TEST_QUERIES_FILE
        if not queries_path.exists():
            raise FileNotFoundError(f"Test queries file not found: {queries_path}")

        raw_queries = self._read_csv(queries_path)

        # Apply instance filter if provided
        if instance_filter is not None:
            raw_queries = self._filter_instances(
                raw_queries, instance_filter, id_key="query_id"
            )

        # Apply limit
        if limit is not None and 0 < limit < len(raw_queries):
            random.seed(seed)
            raw_queries = random.sample(raw_queries, limit)

        # Build QA pairs
        qa_pairs: List[dict[str, Any]] = []
        for row in raw_queries:
            qa_pair: dict[str, Any] = {
                "question": row["question"],
                "answer": row["expected_answer"],
                "query_id": row.get("query_id", ""),
                "query_type": row.get("query_type", ""),
                self.metadata_field_name: row.get("difficulty", ""),
            }

            if load_golden_context:
                qa_pair["golden_context"] = self._build_golden_context(
                    row, csv_data
                )

            qa_pairs.append(qa_pair)

        logger.info(f"Loaded {len(qa_pairs)} QA pairs from {queries_path}")
        return corpus_list, qa_pairs

    # ------------------------------------------------------------------
    # Golden context builder
    # ------------------------------------------------------------------

    def _build_golden_context(
        self, query_row: dict, csv_data: dict[str, List[dict]]
    ) -> str:
        """Extract golden context by resolving ``relevant_evidence_ids``.

        Evidence IDs use prefixes to identify their source CSV:
        - ``SDU`` → sim_device_usage.csv (col: usage_id)
        - ``C``   → call_logs.csv        (col: call_id)
        - ``LE``  → location_events.csv  (col: event_id)
        """
        evidence_str = query_row.get("relevant_evidence_ids", "")
        if not evidence_str:
            return ""

        evidence_ids = [eid.strip() for eid in evidence_str.split(";") if eid.strip()]

        # Prefix → (csv_filename, id_column)
        prefix_map = {
            "SDU": ("sim_device_usage.csv", "usage_id"),
            "C": ("call_logs.csv", "call_id"),
            "LE": ("location_events.csv", "event_id"),
        }

        context_lines: List[str] = []
        for eid in evidence_ids:
            matched = False
            for prefix, (csv_name, id_col) in prefix_map.items():
                if eid.startswith(prefix):
                    rows = csv_data.get(csv_name, [])
                    for r in rows:
                        if r.get(id_col) == eid:
                            parts = [f"{k}={v}" for k, v in r.items() if v]
                            context_lines.append(f"[{csv_name}] " + " | ".join(parts))
                            matched = True
                            break
                    break
            if not matched:
                context_lines.append(f"[unknown] evidence_id={eid}")

        return "\n".join(context_lines)
