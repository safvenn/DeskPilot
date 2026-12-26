import asyncio
from unittest.mock import AsyncMock, Mock

from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

from app.agent.core.graph import build_graph
from app.agent.guardrails.input.combined import GuardrailResult
from app.agent.nodes.chatbot import preserve_ticket_description
from app.agent.schemas.response import StructuredAnswer


def test_ticket_description_uses_only_matching_user_text():
    message = AIMessage(content="", tool_calls=[
        {"name": "create_ticket", "args": {"description": "Screen flickers"}, "id": "1"},
        {"name": "create_ticket", "args": {"description": "Power failure"}, "id": "2"},
    ])
    preserve_ticket_description(message, "Open ticket. Description: Screen flickers.")
    assert message.tool_calls[0]["args"]["description"] == "Screen flickers."
    assert message.tool_calls[1]["args"]["description"] == "Power failure"


def test_policy_search_runs_before_answer_and_resets_between_turns():
    searches = []

    @tool
    def search_knowledge_base(query: str) -> list:
        """Find the applicable policy."""
        searches.append(query)
        return [
            {"source_file": "guide.pdf", "page": 1, "page_content": "Return within a week"},
            {"source_file": "guide.pdf", "page": 0, "page_content": "Hardware requests"},
        ]

    def decision(query="", blocked=False):
        return GuardrailResult(is_injection=blocked, is_allowed=True, reason="test",
                               policy_query=query)

    classify = AsyncMock(side_effect=[
        decision("device return"), decision(), decision("blocked", True), decision("insurance"),
    ])

    async def format_answer(messages):
        catalog = messages[-1].text
        assert "Return within a week" in catalog.split("'S2'")[0]
        assert "Return within a week" not in next(m.text for m in messages if isinstance(m, ToolMessage))
        return StructuredAnswer(sections=[{
            "text": messages[-2].text,
            "source_ids": ["S1"] if messages[-2].text == "One week" else ["invalid"],
        }])

    model = Mock()
    model.with_structured_output.side_effect = lambda schema, **kwargs: Mock(
        ainvoke=classify if schema is GuardrailResult else format_answer
    )
    model.bind_tools.return_value.ainvoke = AsyncMock(side_effect=[
        AIMessage(content="One week"), AIMessage(content="Hello"), AIMessage(content="Covered"),
    ])
    graph = build_graph(model, InMemorySaver())

    async def ask(text):
        result = await graph.ainvoke(
            {"messages": [("user", text)]}, config={"configurable": {"thread_id": "policy"}},
            context={"tools": [search_knowledge_base]},
        )
        return result["final_response"]

    async def run():
        answer = await ask("When must I return a device?")
        assert answer.citations.sources[0].page == 2
        assert (await ask("Hi")).answer == "Hello"
        assert "only assist" in (await ask("Blocked")).answer
        missing = await ask("Is insurance covered?")
        assert "cannot verify" in missing.answer and not missing.citations.sources
        assert searches == ["device return", "insurance"]

    asyncio.run(run())
