from functools import partial

from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph

from app.agent.core.state import ChatContext, State
from app.agent.nodes.chatbot import make_chat_bot
from app.agent.nodes.final_response import make_final_response
from app.agent.nodes.human_approval import human_approval, next_step
from app.agent.nodes.prepare_history import make_prepare_history
from app.agent.nodes.run_tools import run_tools
from app.agent.nodes.input_guardrails import input_guardrail
from app.agent.nodes.refuse import refusal_node
from app.agent.nodes.output_guardrails import output_guardrail


def build_graph(llm: ChatGoogleGenerativeAI, checkpointer: BaseCheckpointSaver):
    def guardrail_condition(state: State):
        return "allowed" if state["guardrail_allowed"] else "blocked"

    builder = StateGraph(State, context_schema=ChatContext)
    builder.add_node("prepare_history", make_prepare_history(llm))
    builder.add_node("chat_bot", make_chat_bot(llm))
    builder.add_node("tools", run_tools)
    builder.add_node("human_approval", human_approval,
                     destinations=("tools", "human_approval", "output_guardrail"))
    builder.add_node("input_guardrail", partial(input_guardrail, llm=llm))
    builder.add_node("refusal", refusal_node)
    builder.add_node("output_guardrail", output_guardrail)
    builder.add_node("final_response", make_final_response(llm))

    builder.add_edge(START, "input_guardrail")
    builder.add_conditional_edges(
        "input_guardrail",
        guardrail_condition,
        {"allowed": "prepare_history", "blocked": "refusal"},
    )
    builder.add_edge("refusal", END)
    builder.add_edge("prepare_history", "chat_bot")
    builder.add_conditional_edges("chat_bot", next_step, ["tools", "human_approval", "final_response"])
    builder.add_edge("tools", "chat_bot")
    builder.add_edge("final_response", "output_guardrail")
    builder.add_edge("output_guardrail", END)
    return builder.compile(checkpointer=checkpointer)
