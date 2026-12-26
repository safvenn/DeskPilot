import asyncio
from contextlib import nullcontext
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import AsyncMock, Mock, patch

from fastapi import Header
from fastapi.testclient import TestClient
from langchain_core.exceptions import OutputParserException
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

from app.agent.core.graph import build_graph
from app.agent.schemas.response import StructuredAnswer
from app.agent.services.citations import build_response, source_catalog
from app.auth.security import get_current_user
from app.main import app


def test_shared_graph_keeps_tools_per_request():
    ready = asyncio.Event()
    callers = []

    async def discover(token):
        @tool
        async def profile() -> str:
            """Return the current user's profile."""
            callers.append(token)
            if len(callers) == 2:
                ready.set()
            await asyncio.wait_for(ready.wait(), timeout=5)
            return token

        return [profile]

    async def answer(messages):
        if isinstance(messages[-1], ToolMessage):
            assert [m.type for m in messages[-3:]] == ["human", "ai", "tool"]
            assert messages[-2].tool_calls[0]["id"] == messages[-1].tool_call_id
            assert messages[-3].content in ("profile", "policy")
            if messages[-3].content == "policy":
                assert messages[2].text == "alice [S1]"
                assert "Policy text" in messages[-1].text
                return AIMessage(content="Policy text")
            return AIMessage(content=messages[-1].content)
        if messages[-1].content == "hello":
            assert [m.text for m in messages[1:]] == ["profile", "alice [S1]", "policy", "Policy text [S1]", "hello"]
            return AIMessage(content="Hi!")
        if messages[-1].content == "count":
            await asyncio.sleep(0.05)
            return AIMessage(content=str(sum(m.text == "count" for m in messages)))
        if messages[-1].content == "policy":
            return AIMessage(content="", tool_calls=[
                dict(name="search_knowledge_base", args={"query": "policy"}, id="2")
            ])
        assert len(messages) == 2
        return AIMessage(content="", tool_calls=[dict(name="profile", args={}, id="1")])

    async def format_answer(messages):
        draft = messages[-2].text
        assert ("manual.pdf" in messages[-1].text) == (draft == "Policy text")
        return StructuredAnswer(sections=[{"text": draft, "source_ids": ["S1"]}])

    llm = Mock(aclose=AsyncMock())
    llm.with_structured_output.return_value.ainvoke = AsyncMock(side_effect=format_answer)
    llm.bind_tools.return_value.ainvoke = AsyncMock(side_effect=answer)
    retriever = Mock()
    retriever.retrive.return_value = [
        {"payload": {"page_content": "Policy text", "source_file": "manual.pdf", "page": 0}}
    ]

    def current_user(authorization: str = Header()):
        return {"token": authorization, "user": SimpleNamespace(id=authorization.split("-")[0])}

    saver = InMemorySaver()
    with (
        patch.dict(app.dependency_overrides, {get_current_user: current_user}),
        patch("app.main.Reranker"),
        patch("app.main.Vector_Store"),
        patch("app.main.RAGRetriver", return_value=retriever),
        patch("app.main.create_llm", return_value=llm),
        patch("app.main.postgres_memory", return_value=nullcontext(saver)),
        patch("app.main.build_graph", wraps=build_graph) as compile_graph,
        patch("app.agent.services.agent_service.get_mcp_tools", side_effect=discover) as discovery,
        TestClient(app) as client,
    ):
        discovery.assert_not_called()

        def ask(user, prompt="profile"):
            response = client.post(
                "/agent/chat", params={"prompt": prompt}, headers={"Authorization": user}
            )
            assert response.status_code == 200
            return response.json()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(ask, ["alice", "bob"]))
            assert [r["answer"] for r in results] == ["alice [S1]", "bob [S1]"]
            assert results[0]["citations"] == [
                {"id": "S1", "type": "mcp", "source": "profile", "page": None}
            ]
        result = ask("alice", "policy")
        assert result == {"answer": "Policy text [S1]", "citations": [
            {"id": "S1", "type": "document", "source": "manual.pdf", "page": 1}
        ]}
        assert ask("alice-refreshed", "hello") == {"answer": "Hi!", "citations": []}
        assert llm.with_structured_output.return_value.ainvoke.await_count == 3
        retriever.retrive.assert_called_once_with("policy", initial_top_k=30, final_top_k=5)
        llm.with_structured_output.return_value.ainvoke.side_effect = OutputParserException("invalid")
        assert ask("alice", "policy") == {"answer": "Policy text", "citations": []}
        assert retriever.retrive.call_count == 2
        with ThreadPoolExecutor(max_workers=2) as pool:
            turns = list(pool.map(lambda _: ask("alice", "count"), range(2)))
            assert sorted(t["answer"] for t in turns) == ["1", "2"]
        compile_graph.assert_called_once_with(llm, saver)
    llm.aclose.assert_awaited_once()
    assert app.state.graph is None


def test_mixed_citations_only_list_referenced_sources_once():
    messages = [
        ToolMessage(name="get_leave_balance", tool_call_id="1", content="8 days"),
        ToolMessage(name="search_knowledge_base", tool_call_id="2", content=(
            '[{"source":"private/policy.pdf","page":2,"page_content":"Carry over"},'
            '{"source":"policy.pdf","page":2,"page_content":"Limit"},'
            '{"source":"unused.csv","page_content":"Other"}]'
        )),
        ToolMessage(name="get_my_tickets", tool_call_id="3", status="error", content="Denied"),
    ]
    sources = source_catalog(messages)
    result = build_response(StructuredAnswer(sections=[
        {"text": "8 days", "source_ids": ["S1", "S1"]},
        {"text": "Limit", "source_ids": ["S2", "S1", "S4"]},
    ]), sources)
    assert result.answer == "8 days [S1]\n\nLimit [S2][S1]"
    assert result.model_dump()["citations"] == [
        {"id": "S1", "type": "mcp", "source": "get_leave_balance", "page": None},
        {"id": "S2", "type": "document", "source": "policy.pdf", "page": 3},
    ]


def test_missing_llm_returns_503():
    with (
        patch.dict(app.dependency_overrides, {get_current_user: lambda: {"token": "test"}}),
        patch("app.main.Reranker"),
        patch("app.main.Vector_Store"),
        patch("app.main.create_llm", return_value=None),
        patch("app.agent.services.agent_service.get_mcp_tools") as discovery,
        TestClient(app) as client,
    ):
        assert client.post("/agent/chat", params={"prompt": "hello"}).status_code == 503
        discovery.assert_not_called()
