import httpx
from app.voice.config import (
    ELEVENLABS_API_KEY,
    ELEVENLABS_VOICE_ID
)


async def generate_speech(text: str) -> bytes:

    url = (
        "https://api.elevenlabs.io/v1/text-to-speech/"
        f"{ELEVENLABS_VOICE_ID}"
    )

    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            url,
            headers={
                "xi-api-key": ELEVENLABS_API_KEY
            },
            params={
                "output_format": "mp3_44100_128"
            },
            json={
                "text": text,
                "model_id": "eleven_flash_v2_5"
            }
        )

        response.raise_for_status()
        return response.content