from langchain_core.runnables import RunnableConfig
from langgraph.prebuilt import ToolNode
from langgraph.runtime import Runtime

from app.agent.core.state import ChatContext, State


async def run_tools(state: State, runtime: Runtime[ChatContext], config: RunnableConfig):
    # MCP tools carry the caller's authorization header. Never share them across runs.
    return await ToolNode(runtime.context["tools"]).ainvoke(state, config)
