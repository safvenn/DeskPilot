import re
from uuid import uuid4

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.runtime import Runtime

from app.agent.core.state import ChatContext, State
from app.agent.prompts.chatbot import CHATBOT_PROMPT
from app.agent.utils.messages import current_turn


def preserve_ticket_description(answer, request):
    """Restore punctuation from a labelled description before approval."""
    for call in answer.tool_calls:
        if call["name"] != "create_ticket":
            continue
        description = call["args"].get("description")
        if not isinstance(description, str) or not description.strip():
            continue
        match = re.search(r"(?im)\bdescription\s*:\s*(.+?)\s*$", request)
        if match and match[1].rstrip(".!?") == description.rstrip(".!?"):
            call["args"]["description"] = match[1]


def make_chat_bot(llm):
    async def chat_bot(state: State, runtime: Runtime[ChatContext]):
        prompt = SystemMessage(content=CHATBOT_PROMPT)
        tools = runtime.context["tools"]
        messages = state["messages"]
        turn = current_turn(messages)
        # Start a policy turn with a real read via ToolNode. Never repeat it on
        # the return edge from the tool or on an approval resume.
        if len(turn) == 1 and state.get("policy_query"):
            if not any(tool.name == "search_knowledge_base" for tool in tools):
                return {"messages": [AIMessage(content="I cannot verify that policy right now.")]}
            return {"messages": [AIMessage(content="", tool_calls=[{
                "name": "search_knowledge_base", "args": {"query": state["policy_query"]},
                "id": str(uuid4()),
            }])]}
        model = llm.bind_tools(tools) if tools else llm
        history = [
            msg for msg in messages[:-len(turn)]
            if isinstance(msg, HumanMessage) or (isinstance(msg, AIMessage) and not msg.tool_calls)
        ]
        if summary := state.get("summary"):
            history.insert(0, AIMessage(content=f"Earlier conversation summary: {summary}"))
        answer = await model.ainvoke([prompt, *history, *turn])
        preserve_ticket_description(answer, turn[0].text)
        return {"messages": [answer]}

    return chat_bot
