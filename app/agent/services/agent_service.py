from fastapi import HTTPException
from langchain_core.messages import HumanMessage

from app.agent.schemas.approval import ApprovalDecision, PendingApproval
from app.agent.schemas.response import ChatResponse
from app.agent.services.approval_service import approval_preview, conversation, get_pending, resume_command
from app.agent.tools.mcp_client import get_mcp_tools
from app.agent.tools.rag_tool import create_rag_tool


async def run_chat(
    *, prompt: str | ApprovalDecision, user, graph, retriever, chat_locks
) -> ChatResponse | PendingApproval:
    resuming = isinstance(prompt, ApprovalDecision)
    async with conversation(user, graph, chat_locks, resuming=resuming) as config:
        pending = await get_pending(graph, config)
        if resuming:
            graph_input = resume_command(pending, prompt)
        elif pending:
            # Never interpret a second chat request as consent, or overwrite the pause.
            return approval_preview(pending)
        else:
            graph_input = {"messages": [HumanMessage(content=prompt)]}

        tools = []
        if not resuming or prompt.decision == "approve":
            tools = [*await get_mcp_tools(user["token"]), create_rag_tool(retriever)]
            if pending and not {a.tool for a in pending.actions} <= {t.name for t in tools}:
                raise HTTPException(409, "A requested tool is no longer available")
        response = await graph.ainvoke(
            graph_input,
            config=config,
            context={"tools": tools},
            durability="sync" if resuming else "async",
        )
        if response.get("__interrupt__"):
            return approval_preview(response["__interrupt__"][0])
        return response["final_response"]
