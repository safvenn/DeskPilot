from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.runtime import Runtime

from app.agent.core.state import ChatContext, State
from app.agent.prompts.chatbot import CHATBOT_PROMPT
from app.agent.utils.messages import current_turn


def make_chat_bot(llm):
    async def chat_bot(state: State, runtime: Runtime[ChatContext]):
        prompt = SystemMessage(content=CHATBOT_PROMPT)
        tools = runtime.context["tools"]
        model = llm.bind_tools(tools) if tools else llm
        messages = state["messages"]
        turn = current_turn(messages)
        history = [
            msg for msg in messages[:-len(turn)]
            if isinstance(msg, HumanMessage) or (isinstance(msg, AIMessage) and not msg.tool_calls)
        ]
        if summary := state.get("summary"):
            history.insert(0, AIMessage(content=f"Earlier conversation summary: {summary}"))
        answer = await model.ainvoke([prompt, *history, *turn])
        return {"messages": [answer]}

    return chat_bot
