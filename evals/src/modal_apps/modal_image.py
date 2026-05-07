import os

import modal

import dotenv

dotenv.load_dotenv()

# --- Configuration ---
CORPUS_FILE = "telecom_corpus.json"
QA_PAIRS_FILE = "telecom_qa_pairs.json"

# --- Shared Image Definition ---
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        # "cognee==0.2.0",
        "deepeval==3.2.6",
        "google-genai==1.9.0",
        "google-generativeai>=0.8.0",
        "python-dotenv>=0.9.9",
        "gdown>=5.2.0",
        "langchain-openai>=0.3.28",
        "litellm>=1.58.0",
        "lightrag-hku[api]>=1.4.1",
        "mem0ai>=0.1.114",
        "nano-vectordb>=0.0.4.3",
        "openai>=1.97.0",
        "plotly>=6.2.0",
        "pydantic>=2.10.5",
        "pydantic-settings>=2.2.1",
        "sqlalchemy>=2.0.39",
        "aiosqlite>=0.20.0",
        "instructor>=1.9.1",
        "lancedb>=0.24.0",
        "kuzu==0.11.3",
        "networkx>=3.4.2",
        "rdflib>=7.1.4",
        "fastapi>=0.116.2",
        "fastapi-users[sqlalchemy]>=15.0.2",
        "structlog>=25.2.0",
        "tenacity>=9.0.0",
        "diskcache>=5.6.3",
        "aiolimiter>=1.2.1",
        "jinja2>=3.1.3",
        "pypdf>=6.6.2",
        "nbformat>=5.7.0",
        "alembic>=1.13.3",
        "limits>=4.4.1",
        "filetype>=1.2.0",
        "typing_extensions>=4.12.2",
        "aiofiles>=23.2.1",
        "aiohttp>=3.13.3",
        "langdetect>=1.0.9",
        "numpy>=1.26.4",
        "tiktoken>=0.8.0",
        "python-multipart>=0.0.22",
        "redis>=5.0.3",
        "pandas>=2.2.2",
        "scikit-learn>=1.6.1",
    )
    .env(
        {
            "OPENAI_API_KEY": os.environ.get("EMBEDDING_API_KEY", ""),
            "OPENAI_API_BASE": os.environ.get("EMBEDDING_ENDPOINT", ""),
            "EMBEDDING_API_KEY": os.environ.get("EMBEDDING_API_KEY", ""),
            "EMBEDDING_ENDPOINT": os.environ.get("EMBEDDING_ENDPOINT", ""),
            "LLM_API_KEY": os.environ.get("LLM_API_KEY", ""),
            "LLM_MODEL": os.environ.get("LLM_MODEL", ""),
            "LLM_PROVIDER": os.environ.get("LLM_PROVIDER", ""),
            "LLM_ENDPOINT": os.environ.get("LLM_ENDPOINT", ""),
            "EMBEDDING_PROVIDER": os.environ.get("EMBEDDING_PROVIDER", ""),
            "EMBEDDING_MODEL": os.environ.get("EMBEDDING_MODEL", ""),
            "EMBEDDING_DIMENSIONS": os.environ.get("EMBEDDING_DIMENSIONS", "1024"),
            "GEMINI_API_KEY": os.environ.get("LLM_API_KEY", ""),
        }
    )
    .add_local_dir("../../cognee", remote_path="/root/cognee")
    .add_local_dir("../../distributed", remote_path="/root/distributed")
    .add_local_dir("qa", remote_path="/root/qa")
    .add_local_dir("modal_apps", remote_path="/root/modal_apps")
    .add_local_file(CORPUS_FILE, f"/root/{CORPUS_FILE}")
    .add_local_file(QA_PAIRS_FILE, f"/root/{QA_PAIRS_FILE}")
)

# --- Graphiti-specific Image Definition ---
graphiti_image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        "python-dotenv>=0.9.9",
        "graphiti-core==0.17.8",
        "langchain-openai>=0.3.28",
        "deepeval>=3.2.8",
        "google-genai==1.9.0",
        "litellm>=1.58.0",
        "plotly>=6.2.0",
        "openai>=1.97.0",
        "neo4j>=5.28.1",
    )
    .env(
        {
            "OPENAI_API_KEY": os.environ.get("OPENAI_API_KEY", ""),
            "LLM_API_KEY": os.environ.get("LLM_API_KEY", ""),
            "LLM_MODEL": os.environ.get("LLM_MODEL", ""),
            "LLM_PROVIDER": os.environ.get("LLM_PROVIDER", ""),
            "EMBEDDING_PROVIDER": os.environ.get("EMBEDDING_PROVIDER", ""),
            "EMBEDDING_MODEL": os.environ.get("EMBEDDING_MODEL", ""),
            "GEMINI_API_KEY": os.environ.get("LLM_API_KEY", ""),
        }
    )
    .add_local_dir("qa", remote_path="/root/qa")
    .add_local_dir("modal_apps", remote_path="/root/modal_apps")
    .add_local_file(CORPUS_FILE, f"/root/{CORPUS_FILE}")
    .add_local_file(QA_PAIRS_FILE, f"/root/{QA_PAIRS_FILE}")
)

# --- Neo4j Image Definition ---
neo4j_env_dict = dict(
    NEO4J_AUTH="neo4j/pleaseletmein",
    NEO4J_ACCEPT_LICENSE_AGREEMENT="yes",
    NEO4J_PLUGINS='["apoc", "graph-data-science"]',
)

neo4j_image = (
    modal.Image.from_dockerfile("modal_apps/Dockerfile.neo4j-custom")
    .env(neo4j_env_dict)
    .add_local_dir("modal_apps", remote_path="/root/modal_apps")
)
