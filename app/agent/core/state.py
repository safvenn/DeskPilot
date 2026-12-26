from typing import TypedDict

from langchain_core.tools import BaseTool
from langgraph.graph import MessagesState

from app.agent.schemas.response import ChatResponse


class State(MessagesState):
    final_response: ChatResponse
    summary: str
    guardrail_allowed: bool


class ChatContext(TypedDict):
    tools: list[BaseTool]
