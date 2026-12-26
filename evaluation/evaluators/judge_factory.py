"""Select an independent evaluation judge without changing the agent."""
import os


def create_judge():
    provider = os.getenv("EVAL_JUDGE_PROVIDER", "ollama").strip().lower()
    if provider == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(model=os.getenv("EVAL_JUDGE_MODEL", "qwen3:4b"),
                          base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
                          temperature=0, reasoning=False, num_ctx=4096)
    if provider == "gemini":
        from app.agent.core.llm import create_llm
        model = create_llm()
        if model is None:
            raise ValueError("Configure Gemini credentials for the judge")
        return model
    raise ValueError(f"Unsupported judge provider: {provider}")
