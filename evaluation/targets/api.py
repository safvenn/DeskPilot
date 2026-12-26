import os
import httpx
from evaluation.config import API_URL, TIMEOUT

def ask(question, token):
    url = os.getenv('DESKPILOT_API_URL') or API_URL
    response = httpx.post(
        f"{url.rstrip('/')}/agent/chat",
        json={"message": question},
        headers={"Authorization": f"Bearer {token}"},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    return response.json()
