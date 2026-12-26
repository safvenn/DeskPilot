import asyncio
from contextlib import asynccontextmanager

from fastapi import HTTPException
from langgraph.types import Command
from pydantic import ValidationError

from app.agent.schemas.approval import WRITE_TOOLS, ApprovalDecision, PendingApproval


@asynccontextmanager
async def conversation(user, graph, chat_locks, *, resuming=False):
    thread_id = str(user["user"].id)
    config = {"configurable": {"thread_id": thread_id}}
    async with chat_locks.setdefault(thread_id, asyncio.Lock()):
        # A second API worker must not execute the same approval concurrently.
        lock = getattr(graph.checkpointer, "approval_lock", None)
        if resuming and lock is not None:
            async with lock(thread_id) as acquired:
                if not acquired:
                    raise HTTPException(409, "Another approval is in progress")
                yield config
        else:
            yield config


def approval_preview(pause) -> PendingApproval:
    return PendingApproval(
        approval_id=pause.id,
        actions=pause.value["actions"],
    )


async def get_pending(graph, config) -> PendingApproval | None:
    snapshot = await graph.aget_state(config)
    return approval_preview(snapshot.interrupts[0]) if snapshot.interrupts else None


def resume_command(pending: PendingApproval | None, decision: ApprovalDecision):
    if pending is None or pending.approval_id != decision.approval_id:
        raise HTTPException(409, "Approval is missing, expired or already handled")
    if decision.decision == "edit":
        target = next((a for a in pending.actions if a.action_id == decision.action_id), None)
        if not target:
            raise HTTPException(422, "Unknown action for this approval")
        try:
            WRITE_TOOLS[target.tool].model_validate({**target.arguments, **decision.changes})
        except ValidationError as exc:
            fields = [str(err["loc"][0]) if err["loc"] else "date range" for err in exc.errors()]
            raise HTTPException(422, f"Invalid action fields: {', '.join(fields)}") from None
    return Command(resume={pending.approval_id: decision.model_dump()})
