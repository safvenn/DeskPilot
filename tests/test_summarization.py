import asyncio
import json
from unittest.mock import AsyncMock, Mock, patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

from app.agent.core.graph import build_graph
from app.agent.memory.summarization import generate_summary, messages_to_summarize
from app.agent.schemas.response import StructuredAnswer


def conversation(count):
    return [
        msg for i in range(count)
        for msg in (HumanMessage(content=f"Question {i}"), AIMessage(content=f"Answer {i}"))
    ] + [HumanMessage(content="Current question")]


@pytest.mark.parametrize("tokens, selected", [(5999, 0), (6000, 0), (6001, 14)])
def test_threshold_keeps_three_complete_exchanges_and_current_question(tokens, selected):
    messages = conversation(10)
    original = list(messages)
    with patch("app.agent.memory.summarization.count_tokens_approximately", return_value=tokens):
        assert messages_to_summarize(messages) == original[:selected]
    assert messages == original


def test_three_exchanges_stay_even_when_large():
    messages = conversation(3)
    messages[0] = HumanMessage(content="large " * 10000)
    assert messages_to_summarize(messages) == []


def test_tool_pair_stays_together_and_old_payload_does_not_trigger_summary():
    messages = conversation(4)
    messages[1:1] = [
        AIMessage(content="", tool_calls=[{"id": "1", "name": "profile", "args": {}}]),
        ToolMessage(content="large " * 10000, tool_call_id="1"),
    ]
    assert messages_to_summarize(messages) == []
    messages[0] = HumanMessage(content="large " * 10000)
    assert messages_to_summarize(messages) == messages[:4]


def test_interrupted_turn_does_not_count_as_a_complete_exchange():
    messages = conversation(4)
    messages[0] = HumanMessage(content="large " * 10000)
    messages.insert(-1, HumanMessage(content="Interrupted question"))
    assert messages_to_summarize(messages) == messages[:2]


def test_summary_uses_only_selected_dialogue_and_previous_summary():
    messages = conversation(4)
    messages[:2] = [
        HumanMessage(content="Correction: Friday. " + " " * 50 + "password=secret"),
        AIMessage(content="", tool_calls=[{"id": "1", "name": "profile", "args": {}}]),
        ToolMessage(content="private record", tool_call_id="1"),
        AIMessage(content="Friday requested [S1]"),
    ]
    with patch("app.agent.memory.summarization.count_tokens_approximately", return_value=6001):
        selected = messages_to_summarize(messages)
    llm = AsyncMock()
    llm.ainvoke.return_value = AIMessage(content="Friday requested. [S1]")
    result = asyncio.run(generate_summary(llm, selected, "Monday. Bearer test-token"))
    assert result == "Friday requested."
    llm.ainvoke.assert_awaited_once()
    system, data = llm.ainvoke.await_args.args[0]
    assert "Monday" not in system.text
    payload = json.loads(data.text)
    assert payload["previous_summary"] == "Monday. [redacted]"
    assert [m["role"] for m in payload["exchanges"]] == ["user", "assistant"]
    assert "Friday" in data.text
    for excluded in ("secret", "private record", "[S1]", "Question 1", "Current question"):
        assert excluded not in data.text
    assert messages[0].text.endswith("password=secret")


def test_empty_selection_skips_model():
    llm = AsyncMock()
    assert asyncio.run(generate_summary(llm, [], "Keep me")) is None
    llm.ainvoke.assert_not_awaited()


@pytest.mark.parametrize("content", ["  ", "word " * 251])
def test_invalid_summary_returns_no_replacement(content):
    llm = AsyncMock()
    llm.ainvoke.return_value = AIMessage(content=content)
    assert asyncio.run(generate_summary(llm, conversation(1)[:-1])) is None


def test_graph_reuses_one_summary_across_tool_rounds_and_preserves_recent_history(allowed_query):
    @tool
    def balance() -> str:
        """Read the current balance."""
        return "8 days"

    llm = Mock()
    llm.ainvoke = AsyncMock(return_value=AIMessage(content="Earlier request"))
    chat = AsyncMock(side_effect=[
        AIMessage(content="", tool_calls=[{"name": "balance", "args": {}, "id": "call"}]),
        AIMessage(content="8 days"),
    ])
    llm.bind_tools.return_value.ainvoke = chat
    llm.with_structured_output.return_value.ainvoke = AsyncMock(
        return_value=StructuredAnswer(sections=[{"text": "8 days", "source_ids": ["S1"]}])
    )
    graph = build_graph(llm, InMemorySaver())
    messages = conversation(4)
    messages[0] = HumanMessage(content="old " * 10000)
    config = {"configurable": {"thread_id": "summary-test"}}
    result = asyncio.run(graph.ainvoke(
        {"messages": messages}, config=config, context={"tools": [balance]}
    ))
    llm.ainvoke.assert_awaited_once()
    assert chat.await_count == 2
    for call in chat.await_args_list:
        sent = call.args[0]
        assert sent[1].type == "ai" and "Earlier request" in sent[1].text
        assert [m.text for m in sent[2:9]] == [m.text for m in messages[2:]]
        assert all("old old" not in m.text for m in sent)
    assert result["final_response"].citations.tools == ["balance"]
    saved = graph.get_state(config).values
    assert saved["summary"] == "Earlier request"
    assert saved["messages"][:7] == messages[2:]
    assert all("old old" not in msg.text for msg in saved["messages"])


@pytest.mark.parametrize("mode", ["short", "empty", "failure"])
def test_graph_uses_original_history_when_no_summary_is_available(mode, allowed_query):
    llm = Mock()
    llm.ainvoke = AsyncMock(return_value=AIMessage(content=""))
    if mode == "failure":
        llm.ainvoke.side_effect = TimeoutError()
    chat = AsyncMock(return_value=AIMessage(content="OK"))
    llm.bind_tools.return_value.ainvoke = chat
    messages = conversation(4)
    if mode != "short":
        messages[0] = HumanMessage(content="old " * 10000)
    graph = build_graph(llm, InMemorySaver())
    config = {"configurable": {"thread_id": mode}}
    asyncio.run(graph.ainvoke(
        {"messages": messages, "summary": "Prior context"}, config=config,
        context={"tools": [Mock()]},
    ))
    assert llm.ainvoke.await_count == (0 if mode == "short" else 1)
    assert [m.text for m in chat.await_args.args[0][1:]] == [
        "Earlier conversation summary: Prior context", *[m.text for m in messages]
    ]
    saved = graph.get_state(config).values
    assert saved["summary"] == "Prior context"
    assert saved["messages"][:-1] == messages
