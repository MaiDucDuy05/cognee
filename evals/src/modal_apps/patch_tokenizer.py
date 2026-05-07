"""Patch TikToken adapter to handle unknown model names gracefully."""
import os

ADAPTER_PATH = "/usr/local/lib/python3.12/site-packages/cognee/infrastructure/llm/tokenizer/TikToken/adapter.py"

OLD_CODE = "            self.tokenizer = tiktoken.encoding_for_model(self.model)"

NEW_CODE = """            try:
                self.tokenizer = tiktoken.encoding_for_model(self.model)
            except KeyError:
                self.tokenizer = tiktoken.get_encoding("cl100k_base")"""

with open(ADAPTER_PATH, "r") as f:
    content = f.read()

if OLD_CODE in content:
    content = content.replace(OLD_CODE, NEW_CODE)
    with open(ADAPTER_PATH, "w") as f:
        f.write(content)
    print("✅ TikToken adapter patched successfully.")
else:
    print("⚠️ Patch target not found (already patched or different version).")
