import sys
import asyncio
from pathlib import Path

# CỐ GẮNG ÉP PROACTOR NGAY LẬP TỨC
if sys.platform == 'win32':
    try:
        if hasattr(asyncio, "WindowsProactorEventLoopPolicy"):
            asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    except Exception:
        pass

import os
import tiktoken

# Tắt telemetry
os.environ["SEND_TELEMETRY"] = "false"

from qa.qa_benchmark_cognee import CogneeConfig, QABenchmarkCognee

# Monkey-patch tiktoken
_original_encoding_for_model = tiktoken.encoding_for_model
def _patched_encoding_for_model(model_name):
    try:
        return _original_encoding_for_model(model_name)
    except KeyError:
        return tiktoken.get_encoding("cl100k_base")
tiktoken.encoding_for_model = _patched_encoding_for_model

async def main():
    # Kiểm tra loại loop thực tế đang chạy
    loop = asyncio.get_running_loop()
    print(f"DEBUG: Event Loop Type: {type(loop)}")

    current_dir = Path(__file__).parent
    
    from cognee.api.v1.search import SearchType
    
    # Sử dụng tham số max_concurrent_pipelines an toàn hơn để tránh Timeout 524
    config = CogneeConfig(
        corpus_limit = None, 
        qa_limit = None,     
        qa_engine = "cognee_graph_completion", 
        search_type = SearchType.GRAPH_COMPLETION,
        top_k = 30, 
        system_prompt_path = str(current_dir / "answer_telecom_benchmark.txt"),
        print_results = True,
        clean_start = False,
        max_concurrent_pipelines = 1,  
        neighborhood_depth = 3,
        neighborhood_seed_top_k = 30, 
        results_file = "telecom_qa_cognee_results.json"
    )

    print(f"Starting local benchmark test with 10 documents (Bulk Mode)...")
    
    benchmark = QABenchmarkCognee.from_jsons(
        corpus_file = str(current_dir / "telecom_corpus.json"),
        qa_pairs_file = str(current_dir / "telecom_qa_pairs.json"),
        config = config,
    )

    # Chạy benchmark
    results = await benchmark.run_benchmark()
    print("\nLocal test completed.")
    print(f"Results summary: {results}")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Stopped by user.")
    except Exception as e:
        print(f"\nFatal error: {e}")
        import traceback
        traceback.print_exc()
