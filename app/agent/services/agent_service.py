import asyncio

from langchain_core.messages import HumanMessage

from app.agent.schemas.response import ChatResponse
from app.agent.tools.mcp_client import get_mcp_tools
from app.agent.tools.rag_tool import create_rag_tool


async def run_chat(*, prompt: str, user, graph, retriever, chat_locks) -> ChatResponse:
    mcp_tools = await get_mcp_tools(user["token"])
    rag_tool = create_rag_tool(retriever)
    tools = [*mcp_tools, rag_tool]

    thread_id = str(user["user"].id)
    # Overlapping requests for the same user must read the previous turn's writes.
    async with chat_locks.setdefault(thread_id, asyncio.Lock()):
        response = await graph.ainvoke(
            {"messages": [HumanMessage(content=prompt)]},
            config={"configurable": {"thread_id": thread_id}},
            context={"tools": tools},
        )
    return response["final_response"]
