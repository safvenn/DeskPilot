from fastapi import APIRouter, Depends, HTTPException, Request

from app.agent.schemas.approval import PendingApproval
from app.agent.schemas.response import ChatResponse
from app.agent.services.agent_service import run_chat
from app.auth.security import get_current_user

router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("/chat")
async def chat(prompt: str, request: Request, user=Depends(get_current_user)) -> ChatResponse | PendingApproval:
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
