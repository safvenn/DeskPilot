def create_llm():
    try:
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model="qwen3:14b",
            base_url="https://perplexed-stack-revocable.ngrok-free.dev",
        )
    except Exception:
        return None
