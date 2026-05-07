"""Generate telecom corpus and QA-pairs JSON files from the synthetic CSV dataset.

This script mirrors ``hotpotqa_instances.py`` but uses the TelecomAdapter
to produce ``telecom_corpus.json`` and ``telecom_qa_pairs.json`` ready for
the QA benchmark pipeline.

Usage
-----
    python telecom_instances.py                        # all 50 queries
    python telecom_instances.py --limit 10             # first 10
    python telecom_instances.py --data-dir /path/to/data
"""

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv
from cognee.eval_framework.benchmark_adapters.telecom_adapter import TelecomAdapter

load_dotenv()


def main():
    parser = argparse.ArgumentParser(description="Generate telecom benchmark JSON files.")
    parser.add_argument(
        "--data-dir",
        type=str,
        default=None,
        help="Path to the directory containing the telecom CSV files. "
        "Defaults to cognee/data/.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of QA pairs to include.",
    )
    parser.add_argument(
        "--out-dir",
        type=str,
        default=None,
        help="Output directory for the JSON files. Defaults to evals/src/.",
    )
    args = parser.parse_args()

    out_dir = Path(args.out_dir) if args.out_dir else Path(__file__).parent
    out_dir.mkdir(parents=True, exist_ok=True) # Low priority: Ensure out_dir exists to avoid crash
    adapter = TelecomAdapter(data_dir=args.data_dir)

    corpus_list, qa_pairs = adapter.load_corpus(
        limit=args.limit,
        load_golden_context=True,
    )

    corpus_file = out_dir / "telecom_corpus.json"
    qa_file = out_dir / "telecom_qa_pairs.json"

    with open(corpus_file, "w", encoding="utf-8") as f:
        json.dump(corpus_list, f, indent=2, ensure_ascii=False)

    with open(qa_file, "w", encoding="utf-8") as f:
        json.dump(qa_pairs, f, indent=2, ensure_ascii=False)

    print(f"[SUCCESS] Wrote {len(corpus_list)} corpus documents -> {corpus_file}")
    print(f"[SUCCESS] Wrote {len(qa_pairs)} QA pairs -> {qa_file}")


if __name__ == "__main__":
    main()
