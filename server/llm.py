import os
from functools import lru_cache

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")


@lru_cache
def get_llm(temperature: float) -> ChatGoogleGenerativeAI:
    """Return a shared Gemini client, created once per temperature."""
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        msg = "GOOGLE_API_KEY not found."
        raise RuntimeError(msg)

    return ChatGoogleGenerativeAI(
        model=MODEL_NAME,
        temperature=temperature,
        google_api_key=api_key,
    )
