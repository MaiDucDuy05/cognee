
import asyncio
import openai
from dotenv import load_dotenv
import os
from pathlib import Path

async def test_connection():
    env_path = Path(__file__).parent.parent.parent / ".env"
    load_dotenv(dotenv_path = env_path)
    
    api_key = os.getenv("LLM_API_KEY")
    api_base = os.getenv("LLM_ENDPOINT")
    model = os.getenv("LLM_MODEL")
    
    print(f"Testing connection to: {api_base}")
    print(f"Using model: {model}")
    
    client = openai.AsyncOpenAI(
        api_key = api_key,
        base_url = api_base,
    )
    
    try:
        print("Sending request...")
        response = await client.chat.completions.create(
            model = model,
            messages = [{"role": "user", "content": "Say 'Connection OK' if you can hear me."}],
            max_tokens = 10
        )
        print(f"Response: {response.choices[0].message.content}")
        print("✅ Connection is working perfectly!")
    except Exception as e:
        print(f"❌ Connection failed: {e}")

if __name__ == "__main__":
    asyncio.run(test_connection())
