from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.agent.schemas.approval import ApprovalDecision, PendingApproval
from app.agent.schemas.response import ChatResponse
from app.agent.services.agent_service import run_chat
from app.agent.services.approval_service import approval_preview, conversation, get_pending
from app.auth.dependencies import get_current_user

router = APIRouter(prefix="/agent", tags=["agent"])


@router.get("/pending")
async def pending(request: Request, response: Response, user=Depends(get_current_user)) -> PendingApproval | None:
    response.headers["Cache-Control"] = "no-store"
    state = request.app.state
    if state.graph is None:
        raise HTTPException(503, "Agent is unavailable")
    async with conversation(user, state.graph, state.chat_locks) as config:
        pending = await get_pending(state.graph, config)
        return approval_preview(pending) if pending else None


@router.post("/resume")
async def resume(
    decision: ApprovalDecision, request: Request, user=Depends(get_current_user)
) -> ChatResponse | PendingApproval:
    state = request.app.state
    if state.graph is None:
        raise HTTPException(503, "Agent is unavailable")
    return await run_chat(
        prompt=decision, user=user, graph=state.graph,
        retriever=state.retriever, chat_locks=state.chat_locks,
    )
