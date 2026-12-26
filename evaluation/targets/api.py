import httpx
from evaluation.config import API_URL, TIMEOUT

def ask(question, token):
    response = httpx.post(
        f"{API_URL.rstrip('/')}/agent/chat",
        json={"message": question},
        headers={"Authorization": f"Bearer {token}"},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    return response.json()
