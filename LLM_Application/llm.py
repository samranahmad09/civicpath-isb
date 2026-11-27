import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
RETRY = ("429", "500", "503", "504", "RESOURCE_EXHAUSTED", "UNAVAILABLE", "INTERNAL", "DEADLINE_EXCEEDED")


def generate(system, prompt, model=None):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not set. Copy .env.example to .env and add your Gemini API key.")
    client = genai.Client(api_key=key, http_options=types.HttpOptions(
        timeout=120000, retry_options=types.HttpRetryOptions(attempts=1)))
    config = types.GenerateContentConfig(system_instruction=system, temperature=0, max_output_tokens=2048)
    for attempt in range(4):
        try:
            return client.models.generate_content(model=model or MODEL, contents=prompt, config=config).text or ""
        except Exception as error:
            if attempt == 3 or not any(code in str(error) for code in RETRY):
                raise
            time.sleep(10 * (attempt + 1))
