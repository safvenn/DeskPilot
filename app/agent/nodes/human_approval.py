from langchain_core.messages import AIMessage, ToolMessage
from langgraph.prebuilt import tools_condition
from langgraph.types import Command, interrupt
from pydantic import ValidationError

from app.agent.core.state import State
from app.agent.schemas.approval import WRITE_TOOLS, LeaveRequest, ProposedAction
from app.agent.schemas.response import ChatResponse


FIELD_LABELS = {
    "leave_type": "leave type",
    "start_date": "leave start date (YYYY-MM-DD)",
    "end_date": "leave end date (YYYY-MM-DD)",
    "title": "short title",
    "description": "issue details",
    "category": "HR or IT category",
    "leave_id": "leave request ID",
    "ticket_id": "ticket ID",
    "status": "requested status",
}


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


def clarify_batch(message, missing):
    questions = []
    for call in message.tool_calls:
        labels = missing.get(call["id"], [])
        if labels:
            questions.append(f"{call['name'].replace('_', ' ')}: {', '.join(labels)}")
    answer = "Before I can prepare this request, please provide " + "; ".join(questions) + "."
    return cancel_batch(message, answer)


def human_approval(state: State):
    message = state["messages"][-1]
    actions = []
    missing = {}
    try:
        for index, call in enumerate(message.tool_calls):
            schema = WRITE_TOOLS.get(call["name"])
            if schema is None:
                continue
            try:
                args = schema.model_validate(call["args"])
            except ValidationError as exc:
                fields = [
                    FIELD_LABELS.get(str(error["loc"][0]), str(error["loc"][0]))
                    for error in exc.errors()
                    if error["type"] == "missing" and error.get("loc")
                ]
                if not fields:
                    return cancel_batch(
                        message,
                        "I couldn't verify the requested details. Please clarify the dates and request information before I continue.",
                    )
                missing[call["id"]] = fields
                continue
            days = None
            if isinstance(args, LeaveRequest):
                days = (args.end_date - args.start_date).days + 1
            actions.append(ProposedAction(
                action_id=str(index), tool=call["name"],
                arguments=args.model_dump(mode="json"), duration_days=days,
            ))
    except ValidationError:
        return cancel_batch(message, "I couldn't verify the requested details. No action was taken.")

    if missing:
        return clarify_batch(message, missing)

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
