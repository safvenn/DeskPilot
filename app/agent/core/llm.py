"""Groq chat models shared by the API, notebook and evaluations."""
import os

import httpx
from dotenv import load_dotenv
from langchain_groq import ChatGroq

DEFAULT_MODEL = "openai/gpt-oss-20b"


def create_llm(model: str | None = None, *, http_async_client: httpx.AsyncClient | None = None) -> ChatGroq:
    load_dotenv()
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        raise ValueError("GROQ_API_KEY is required for Groq inference")
    return ChatGroq(
        model=model or os.getenv("GROQ_MODEL") or DEFAULT_MODEL,
        api_key=api_key,
        temperature=0,
        http_async_client=http_async_client,
    )
