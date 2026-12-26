from fastapi import APIRouter, Depends, HTTPException, Request
from langchain_core.messages import HumanMessage

from app.agent.citations import ChatResponse
from app.agent.mcp_client import get_mcp_tools
from app.auth.security import get_current_user
from app.agent.tools.rag_tool import create_rag_tool
router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("/chat")
async def chat(prompt: str, request: Request, user=Depends(get_current_user)) -> ChatResponse:
    graph = request.app.state.graph
    if graph is None:
        raise HTTPException(503, "Gemini is not configured")

    mcp_tools = await get_mcp_tools(user["token"])
    rag_tool = create_rag_tool(request.app.state.retriever)
    tools = [*mcp_tools, rag_tool]

    response = await graph.ainvoke(
        {"messages": [HumanMessage(content=prompt)]},
        context={"tools": tools},
    )
    return response["final_response"]
