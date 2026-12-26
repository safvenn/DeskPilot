from langchain_core.messages import AIMessage, ToolMessage
from langgraph.prebuilt import tools_condition
from langgraph.types import Command, interrupt
from pydantic import ValidationError

from app.agent.core.state import State
from app.agent.schemas.approval import WRITE_TOOLS, LeaveRequest, ProposedAction
from app.agent.schemas.response import ChatResponse


def next_step(state: State):
    if tools_condition(state) != "tools":
        return "final_response"
    calls = state["messages"][-1].tool_calls
    if any(call["name"] in WRITE_TOOLS for call in calls):
        return "human_approval"
    return "tools"


def cancel_batch(message, answer):
    # Close each outstanding call so future model history remains well-formed.
    results = [
        ToolMessage(content=answer, tool_call_id=call["id"], name=call["name"], status="error")
        for call in message.tool_calls
    ]
    return Command(goto="output_guardrail", update={
        "messages": [*results, AIMessage(content=answer)],
        "final_response": ChatResponse(answer=answer),
    })


def human_approval(state: State):
    message = state["messages"][-1]
    actions = []
    try:
        for index, call in enumerate(message.tool_calls):
            schema = WRITE_TOOLS.get(call["name"])
            if schema is None:
                continue
            args = schema.model_validate(call["args"])
            days = None
            if isinstance(args, LeaveRequest):
                days = (args.end_date - args.start_date).days + 1
            actions.append(ProposedAction(
                action_id=str(index), tool=call["name"],
                arguments=args.model_dump(mode="json"), duration_days=days,
            ))
    except ValidationError:
        return cancel_batch(message, "I couldn't verify the proposed details. No action was taken.")

    # LangGraph restarts this node on resume. Keep everything before interrupt pure.
    decision = interrupt({"actions": [action.model_dump() for action in actions]})
    if decision["decision"] == "reject":
        return cancel_batch(message, "Cancelled. None of the pending actions were executed.")

    calls = list(message.tool_calls)
    for action in actions:
        index = int(action.action_id)
        args = action.arguments
        if decision["decision"] == "edit" and action.action_id == decision["action_id"]:
            args = {**args, **decision["changes"]}
        calls[index] = {**calls[index], "args": args}
    updated = message.model_copy(update={"tool_calls": calls})
    return Command(
        goto="tools" if decision["decision"] == "approve" else "human_approval",
        update={"messages": [updated]},
    )
