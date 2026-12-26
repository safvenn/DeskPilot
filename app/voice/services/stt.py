import httpx
from app.voice.config import GROQ_API_KEY


async def transcribe(audio: bytes, filename: str) -> str:

    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            "https://api.groq.com/openai/v1/audio/transcriptions",
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}"
            },
            files={
                "file": (filename, audio)
            },
            data={
                "model": "whisper-large-v3-turbo",
                "response_format": "json"
            }
        )

        response.raise_for_status()
        return response.json()["text"]