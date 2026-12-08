"""Quick check that the LLM settings in .env work.

Run from the project folder:  python backend/scripts/check_llm.py
"""
import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))  # backend/.env

client = OpenAI(base_url=os.environ["LLM_BASE_URL"], api_key=os.environ["LLM_API_KEY"])
response = client.chat.completions.create(
    model=os.environ["LLM_MODEL"],
    messages=[{"role": "user", "content": "Reply with exactly: connection ok"}],
    temperature=0,
)
print("Model:", os.environ["LLM_MODEL"])
print("Reply:", response.choices[0].message.content)
