import base64
import httpx

from fastapi import (
    APIRouter, UploadFile, File,
    Request, Depends, HTTPException
)

from app.auth.dependencies import get_current_user
from app.agent.services.agent_service import run_chat
from app.voice.services.stt import transcribe
from app.voice.services.tts import generate_speech
from app.agent.routes.approval_routes import resume
from app.agent.schemas.approval import ApprovalDecision, PendingApproval

router = APIRouter(prefix="/voice", tags=["Voice"])


@router.post("/chat")
async def voice_chat(
    request: Request,
    audio: UploadFile = File(...),
    user=Depends(get_current_user)
):
    if request.app.state.graph is None:
        raise HTTPException(503, "Agent unavailable")

    audio_bytes = await audio.read(10 * 1024 * 1024 + 1)

    if len(audio_bytes) > 10 * 1024 * 1024:
        raise HTTPException(413, "Audio file too large")

    # 1. Speech-to-Text
    try:
        prompt = await transcribe(
            audio_bytes,
            audio.filename or "audio.wav"
        )
    except httpx.HTTPError:
        raise HTTPException(502, "Transcription failed")

    if not prompt.strip():
        raise HTTPException(400, "No speech detected")

    # 2. Existing LangGraph agent
    result = await run_chat(
        prompt=prompt,
        user=user,
        graph=request.app.state.graph,
        retriever=request.app.state.retriever,
        chat_locks=request.app.state.chat_locks
    )
    return await spoken_answer(result)


@router.post("/resume")
async def voice_resume(decision: ApprovalDecision, request: Request, user=Depends(get_current_user)):
    return await spoken_answer(await resume(decision, request, user))


async def spoken_answer(result):
    if isinstance(result, PendingApproval):
        return result

    # 3. Text-to-Speech
    try:
        speech = await generate_speech(result.answer)
    except httpx.HTTPError:
        return {**result.model_dump(), "speech_failed": True}

    return {
        "answer": result.answer,
        "citations": result.citations,
        "audio": base64.b64encode(speech).decode("utf-8"),
        "audio_type": "audio/mpeg"
    }
