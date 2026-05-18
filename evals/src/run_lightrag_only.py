import asyncio
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# CỐ GẮNG ÉP PROACTOR NGAY LẬP TỨC TRÊN WINDOWS
if sys.platform == 'win32':
    try:
        import asyncio.windows_events
        if hasattr(asyncio, "WindowsProactorEventLoopPolicy"):
             asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    except Exception:
        pass

import tiktoken

# Tắt telemetry
os.environ["SEND_TELEMETRY"] = "false"

# Monkey-patch tiktoken để tránh lỗi encoding
_original_encoding_for_model = tiktoken.encoding_for_model
def _patched_encoding_for_model(model_name):
    try:
        return _original_encoding_for_model(model_name)
    except KeyError:
        return tiktoken.get_encoding("cl100k_base")
tiktoken.encoding_for_model = _patched_encoding_for_model

# Lấy thông tin từ .env
load_dotenv()
api_key = os.getenv("LLM_API_KEY")
api_base = os.getenv("LLM_ENDPOINT")

# Monkey-patch AsyncOpenAI TRƯỚC KHI LightRAG khởi tạo client
import openai
_original_init = openai.AsyncOpenAI.__init__
def _patched_init(self, *args, **kwargs):
    if 'api_key' not in kwargs or kwargs['api_key'] is None:
        kwargs['api_key'] = api_key
    if 'base_url' not in kwargs or kwargs['base_url'] is None:
        kwargs['base_url'] = api_base
    if 'timeout' not in kwargs:
        kwargs['timeout'] = 900.0
    _original_init(self, *args, **kwargs)
openai.AsyncOpenAI.__init__ = _patched_init

# Cũ: ÉP BIẾN MÔI TRƯỜNG CHO OPENAI CLIENT (LightRAG có thể bỏ qua cái này nếu nó dùng config cứng)
os.environ["OPENAI_API_KEY"] = api_key
os.environ["OPENAI_BASE_URL"] = api_base

from qa.qa_benchmark_lightrag import QABenchmarkLightRAG, LightRAGConfig

async def main():
    current_dir = Path(__file__).parent
    corpus_file = str(current_dir / "telecom_corpus.json")
    qa_pairs_file = str(current_dir / "telecom_qa_pairs.json")

    config = LightRAGConfig(
        query_mode = "hybrid",
        results_file = "telecom_qa_lightrag_results.json"
    )

    print(f"\n" + "="*60)
    print(f"STARTING BENCHMARK: QABenchmarkLightRAG")
    print(f"Endpoint: {api_base}")
    print("="*60)

    try:
        benchmark = QABenchmarkLightRAG.from_jsons(
            corpus_file = corpus_file,
            qa_pairs_file = qa_pairs_file,
            config = config,
        )
        
        # Chạy toàn bộ pipeline
        await benchmark.run_benchmark()
        
        print(f"\nCOMPLETED: QABenchmarkLightRAG")
        print(f"Results saved to: {config.results_file}")
    except Exception as e:
        print(f"\nERROR running QABenchmarkLightRAG: {e}")
        import traceback
        traceback.print_exc()
    
    # Cho phép các background tasks dọn dẹp
    await asyncio.sleep(5)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nStopped by user.")
    except Exception as e:
        print(f"\nFatal error: {e}")
        import traceback
        traceback.print_exc()
