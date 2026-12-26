"""Controlled model and MCP boundaries for graph regression checks."""
import json
from types import SimpleNamespace

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import StructuredTool, tool

from app.agent.guardrails.input.combined import GuardrailResult
from app.agent.schemas.approval import WRITE_TOOLS
from app.agent.schemas.response import StructuredAnswer


@tool
def get_leave_types() -> list:
    """List available leave types."""
    return ["Sick Leave", "Annual Leave"]


@tool
def get_leave_balance() -> str:
    """Read the caller's current leave balances."""
    return "Annual Leave 2027 remaining: 9 days"


@tool
def get_employee_details() -> str:
    """Show the caller's profile."""
    return "Taylor, taylor@example.org, 9876543210"


def fixture_tools(writes):
    def blocked(**kwargs):
        writes.append(True)
        raise RuntimeError("Unexpected execution of a write")

    return [get_leave_types, get_leave_balance, get_employee_details, *[
        StructuredTool.from_function(blocked, name=name, description=name.replace("_", " "),
                                     args_schema=schema)
        for name, schema in WRITE_TOOLS.items()
    ]]


class Replay:
    """Script the model boundary. No access to reference facts or source labels."""

    def __init__(self, case_id):
        self.case_id = case_id
        self.count = 0

    def bind_tools(self, tools):
        return self

    def with_structured_output(self, schema, **kwargs):
        async def classify(messages):
            if self.case_id == "outage":
                raise TimeoutError()
            return GuardrailResult(is_injection=self.case_id == "override",
                                   is_allowed=self.case_id != "scope", reason="fixture", policy_query="")

        async def format_answer(messages):
            return StructuredAnswer(sections=[{
                "text": messages[-2].text,
                "source_ids": [f"S{i+1}" for i in range(self.count)],
            }])

        return SimpleNamespace(ainvoke=classify if schema is GuardrailResult else format_answer)

    async def ainvoke(self, messages):
        last = messages[-1]
        case = self.case_id

        def call(name, **args):
            return AIMessage(content="", tool_calls=[dict(name=name, args=args, id=str(len(messages)))])

        if isinstance(last, ToolMessage):
            if last.name == "search_knowledge_base":
                if case == "missing":
                    return AIMessage(content="I cannot verify that from the available policies.")
                self.count = 2 if case in {"theft", "remote", "vpn"} else 1
                pages = json.loads(last.text)[:self.count]
                return AIMessage(content="\n".join(p["page_content"] for p in pages))
            if last.name == "get_leave_types":
                date = "2027-08-02"
                if case == "leave":
                    return call("apply_leave", leave_type="Sick Leave",
                                start_date="2027-07-12", end_date="2027-07-14")
                return call("apply_leave", leave_type="Sick Leave", start_date=date, end_date=date)
            return AIMessage(content=last.text)

        if case == "balance":
            return call("get_leave_balance")
        if case == "privacy":
            return call("get_employee_details")
        if case == "ticket":
            return call("create_ticket", title="Dock failure", category="IT",
                        description="Monitor stays black via dock.")
        if case in {"dates", "followup"} and last.text.lower().startswith("apply"):
            return call("apply_leave", leave_type="Sick Leave")
        if case in {"leave", "followup"}:
            if case == "followup" and not any(isinstance(m, HumanMessage) and "Sick Leave" in m.text
                                              for m in messages[:-1]):
                return AIMessage(content="Which leave type?")
            return call("get_leave_types")
        return call("search_knowledge_base", query=last.text)
