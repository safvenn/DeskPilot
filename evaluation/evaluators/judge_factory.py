"""Use a separate Groq model for grading synthetic answers."""
import os

from dotenv import load_dotenv

from app.agent.core.llm import DEFAULT_MODEL, create_llm


def create_judge():
    load_dotenv()
    provider = os.getenv("EVAL_JUDGE_PROVIDER", "groq").strip().lower()
    if provider != "groq":
        raise ValueError(f"Unsupported judge provider: {provider}")
    return create_llm(os.getenv("EVAL_JUDGE_MODEL") or DEFAULT_MODEL)
