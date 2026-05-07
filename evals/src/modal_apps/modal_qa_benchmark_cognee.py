import asyncio
import datetime
import os
from dataclasses import asdict
from pathlib import Path

import modal

from qa.qa_benchmark_cognee import CogneeConfig, QABenchmarkCognee  # type: ignore

from modal_apps.modal_image import image  # type: ignore

APP_NAME = "qa-benchmark-cognee"
VOLUME_NAME = "qa-benchmarks"
BENCHMARK_NAME = "cognee"
QA_PAIRS_FILE = Path("telecom_qa_pairs.json")
CORPUS_FILE = Path("telecom_corpus.json")


def _create_benchmark_folder(
    volume_name: str, benchmark_name: str, timestamp: str, qa_engine: str
) -> str:
    """Create benchmark folder structure and return the answers folder path."""
    benchmark_folder = f"/{volume_name}/{benchmark_name}_{qa_engine}_{timestamp}"
    answers_folder = f"{benchmark_folder}/answers"

    # Create directories if they don't exist
    os.makedirs(answers_folder, exist_ok=True)

    return answers_folder


volume = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True)

app = modal.App(APP_NAME, image=image, secrets=[modal.Secret.from_dotenv()])


@app.function(
    volumes={f"/{VOLUME_NAME}": volume},
    timeout=7200,
    cpu=4,
    memory=16384,
)
def run_cognee_benchmark(config_params: dict, dir_suffix: str):
    """Run the Cognee QA benchmark on Modal."""
    print("Received benchmark request for Cognee.")

    # Monkey-patch tiktoken to handle custom model names (e.g. FPT's multilingual-e5-large)
    import tiktoken
    _original_encoding_for_model = tiktoken.encoding_for_model
    def _patched_encoding_for_model(model_name):
        try:
            return _original_encoding_for_model(model_name)
        except KeyError:
            return tiktoken.get_encoding("cl100k_base")
    tiktoken.encoding_for_model = _patched_encoding_for_model
    print("✅ Patched tiktoken.encoding_for_model for custom embedding models.")

    # Create benchmark folder structure
    qa_engine = config_params.get("qa_engine", "cognee_graph_completion")
    answers_folder = _create_benchmark_folder(VOLUME_NAME, BENCHMARK_NAME, dir_suffix, qa_engine)
    print(f"Created benchmark folder: {answers_folder}")

    import os
    import shutil
    
    # Force Cognee to use this explicit directory for all its data
    os.environ["DATA_ROOT_DIRECTORY"] = "/root/.cognee_system"
    os.environ["SYSTEM_ROOT_DIRECTORY"] = "/root/.cognee_system"
    os.environ["COGNEE_DATA_ROOT_DIRECTORY"] = "/root/.cognee_system"
    os.environ["COGNEE_SYSTEM_ROOT_DIRECTORY"] = "/root/.cognee_system"

    # Explicitly remove any accidentally copied local data directories to prevent "e:\" path errors
    for local_dir in ["/root/cognee/.cognee_system", "/root/cognee/.data_storage", "/root/.cognee_system", "/root/.data_storage"]:
        if os.path.exists(local_dir):
            print(f"🧹 Cleaning up existing directory: {local_dir}")
            shutil.rmtree(local_dir)
    
    os.makedirs("/root/.cognee_system", exist_ok=True)
    
    import cognee
    def get_cognee_dir():
        dirs = ["/root/.cognee_system", "/root/.data_storage", "/root/.cognee", "/.cognee_system", "/.data_storage"]
        
        try:
            from cognee.base_config import get_base_config
            base_config = get_base_config()
            if hasattr(base_config, "system_root_directory"):
                dirs.insert(0, base_config.system_root_directory)
            if hasattr(base_config, "data_root_directory"):
                dirs.insert(0, base_config.data_root_directory)
        except Exception:
            pass
        for d in dirs:
            if d:
                d_str = str(d)
                if os.path.exists(d_str):
                    return d_str
        return "/root/.cognee_system"

    # Keep database on local ephemeral disk to avoid LanceDB file locking issues on network volumes
    ephemeral_db_dir = get_cognee_dir()
    volume_backup_dir = f"/{VOLUME_NAME}/.cognee_system_backup"

    clean_start = config_params.get("clean_start", True)

    # Restore from volume if not a clean start
    if not clean_start and os.path.exists(volume_backup_dir):
        print(f"📥 Restoring database from Volume to {ephemeral_db_dir}...")
        shutil.copytree(volume_backup_dir, ephemeral_db_dir, dirs_exist_ok=True)
    else:
        print("🆕 Starting with a clean database (or no backup found).")

    config = CogneeConfig(**config_params)

    benchmark = QABenchmarkCognee.from_jsons(
        corpus_file=f"/root/{CORPUS_FILE.name}",
        qa_pairs_file=f"/root/{QA_PAIRS_FILE.name}",
        config=config,
    )

    print(f"Starting benchmark for {benchmark.system_name}...")
    try:
        benchmark.run()
        print(f"Benchmark finished. Results saved to {config.results_file}")
    finally:
        # Debugging: search for the actual db
        import glob
        try:
            print("🔍 DEBUG: Searching for databases folder in /root...")
            found_paths = glob.glob("/root/**/databases", recursive=True)
            if not found_paths:
                print("🔍 DEBUG: Searching in /tmp...")
                found_paths = glob.glob("/tmp/**/databases", recursive=True)
                
            print(f"🔍 DEBUG: Found databases paths: {found_paths}")
            if found_paths:
                # e.g. /path/to/.cognee_system/databases
                # We want the parent of 'databases' which is .cognee_system
                db_dir = os.path.dirname(found_paths[0])
                print(f"🔍 DEBUG: Identified ephemeral_db_dir as: {db_dir}")
                
                print(f"📤 Saving database to Volume at {volume_backup_dir} from {db_dir}...")
                shutil.copytree(db_dir, volume_backup_dir, dirs_exist_ok=True)
                volume.commit()
            else:
                print("⚠️ No lancedb found anywhere on the filesystem.")
        except Exception as e:
            print(f"Error finding db: {e}")
            
        # EXTRA DEBUGGING
        if hasattr(cognee, "config"):
            print(f"🔍 COGNEE CONFIG DEBUG: data_root = {getattr(cognee.config, 'data_root_directory', 'N/A')}")
            print(f"🔍 COGNEE CONFIG DEBUG: system_root = {getattr(cognee.config, 'system_root_directory', 'N/A')}")
        else:
            print("🔍 COGNEE CONFIG DEBUG: cognee has no config attribute")


# qa_engine: str = 'cognee_graph_completion', 'cognee_graph_completion_cot', 'cognee_graph_completion_context_extension'
@app.local_entrypoint()
async def main(
    runs: int = 1,
    corpus_limit: int | None = None,
    qa_limit: int | None = None,
    qa_engine: str = "cognee_graph_completion",  # 'cognee_graph_completion_cot', 'cognee_graph_completion_context_extension'
    top_k: int = 15,
    system_prompt_path: str = "answer_simple_question_benchmark2.txt",
    clean_start: bool = True,
    print_results: bool = True,
    delay_seconds: int = 0,  
    batch_delay_seconds: int = 0,  # Delay (seconds) between each document during corpus loading
):
    """Trigger Cognee QA benchmark runs on Modal."""
    print(f"🚀 Launching {runs} Cognee QA benchmark run(s) on Modal with these parameters:")
    print(f"  - runs: {runs}")
    print(f"  - corpus_limit: {corpus_limit}")
    print(f"  - qa_limit: {qa_limit}")
    print(f"  - qa_engine: {qa_engine}")
    print(f"  - top_k: {top_k}")
    print(f"  - system_prompt_path: {system_prompt_path}")
    print(f"  - clean_start: {clean_start}")
    print(f"  - print_results: {print_results}")
    print(f"  - delay_seconds: {delay_seconds}")
    print(f"  - batch_delay_seconds: {batch_delay_seconds}")

    # Generate unique timestamp for this benchmark session
    base_timestamp = datetime.datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    config_params_list = []

    for run_num in range(runs):
        config = CogneeConfig(
            corpus_limit=corpus_limit,
            qa_limit=qa_limit,
            qa_engine=qa_engine,
            top_k=top_k,
            system_prompt_path=system_prompt_path,
            clean_start=clean_start,
            print_results=print_results,
            batch_delay_seconds=batch_delay_seconds,
        )
        config_params = asdict(config)

        # Create unique filename for this run
        unique_filename = f"run_{run_num + 1:03d}.json"
        config_params["results_file"] = (
            f"/{VOLUME_NAME}/{BENCHMARK_NAME}_{qa_engine}_{base_timestamp}/answers/{unique_filename}"
        )

        config_params_list.append(config_params)

    # Run benchmarks sequentially using async .remote to avoid cancellation
    for i, params in enumerate(config_params_list):
        # Wait between runs to let Gemini quota reset (skip delay before first run)
        if i > 0 and delay_seconds > 0:
            print(f"⏳ Waiting {delay_seconds}s for API quota to reset...")
            await asyncio.sleep(delay_seconds)

        print(f"▶️ Starting run {i+1}/{runs}, saving results to {params['results_file']}")
        await run_cognee_benchmark.remote.aio(params, base_timestamp)
        print(f"✅ Run {i+1}/{runs} completed.")

    print(f"✅ All {runs} benchmark task(s) completed successfully.")
