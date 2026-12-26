from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import tools_condition

from app.agent.core.state import ChatContext, State
from app.agent.nodes.chatbot import make_chat_bot
from app.agent.nodes.final_response import make_final_response
from app.agent.nodes.prepare_history import make_prepare_history
from app.agent.nodes.run_tools import run_tools


def build_graph(llm: ChatGoogleGenerativeAI, checkpointer: BaseCheckpointSaver):
    builder = StateGraph(State, context_schema=ChatContext)
    builder.add_node("prepare_history", make_prepare_history(llm))
    builder.add_node("chat_bot", make_chat_bot(llm))
    builder.add_node("tools", run_tools)
    builder.add_node("final_response", make_final_response(llm))

    builder.add_edge(START, "prepare_history")
    builder.add_edge("prepare_history", "chat_bot")
    builder.add_conditional_edges("chat_bot", tools_condition, {"tools": "tools", END: "final_response"})
    builder.add_edge("tools", "chat_bot")
    builder.add_edge("final_response", END)
    return builder.compile(checkpointer=checkpointer)
