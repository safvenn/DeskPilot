from fastapi import APIRouter, Body, Depends, HTTPException, Request

from app.agent.schemas.approval import PendingApproval
from app.agent.schemas.response import ChatResponse
from app.agent.services.agent_service import run_chat
from app.auth.dependencies import get_current_user

router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("/chat")
async def chat(
    request: Request, prompt: str | None = None,
    message: str | None = Body(None, embed=True),
    user=Depends(get_current_user),
) -> ChatResponse | PendingApproval:
    # Keep legacy query clients working. New clients keep prompts out of access logs.
    prompt = message if message is not None else prompt
    if not prompt or not prompt.strip():
        raise HTTPException(422, "Message required")
    graph = request.app.state.graph
    if graph is None:
        raise HTTPException(503, "Gemini is not configured")

    return await run_chat(
        prompt=prompt,
        user=user,
        graph=graph,
        retriever=request.app.state.retriever,
        chat_locks=request.app.state.chat_locks,
    )
