import asyncio
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import AsyncMock, Mock, patch

from fastapi import Header
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool

from app.agent.agent import build_graph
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
            assert [m.type for m in messages] == ["system", "human", "ai", "tool"]
            assert messages[-2].tool_calls[0]["id"] == messages[-1].tool_call_id
            assert messages[1].content in ("profile", "policy")
            return AIMessage(content=messages[-1].content)
        if messages[-1].content == "policy":
            return AIMessage(content="", tool_calls=[
                dict(name="search_knowledge_base", args={"query": "policy"}, id="2")
            ])
        return AIMessage(content="", tool_calls=[dict(name="profile", args={}, id="1")])

    llm = Mock(aclose=AsyncMock())
    llm.bind_tools.return_value.ainvoke = AsyncMock(side_effect=answer)
    retriever = Mock()
    retriever.retrive.return_value = [
        {"payload": {"page_content": "Policy text", "source_file": "manual.pdf", "page": 0}}
    ]

    def current_user(authorization: str = Header()):
        return {"token": authorization}

    with (
        patch.dict(app.dependency_overrides, {get_current_user: current_user}),
        patch("app.main.Reranker"),
        patch("app.main.Vector_Store"),
        patch("app.main.RAGRetriver", return_value=retriever),
        patch("app.main.create_llm", return_value=llm),
        patch("app.main.build_graph", wraps=build_graph) as compile_graph,
        patch("app.agent.routes.agent_routes.get_mcp_tools", side_effect=discover) as discovery,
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
            assert list(pool.map(ask, ["alice", "bob"])) == ["alice", "bob"]
        result = ask("alice", "policy")
        assert "manual.pdf" in result and "Policy text" in result
        retriever.retrive.assert_called_once_with("policy", initial_top_k=30, final_top_k=5)
        compile_graph.assert_called_once_with(llm, retriever)
    llm.aclose.assert_awaited_once()
    assert app.state.graph is None


def test_missing_llm_returns_503():
    with (
        patch.dict(app.dependency_overrides, {get_current_user: lambda: {"token": "test"}}),
        patch("app.main.Reranker"),
        patch("app.main.Vector_Store"),
        patch("app.main.create_llm", return_value=None),
        patch("app.agent.routes.agent_routes.get_mcp_tools") as discovery,
        TestClient(app) as client,
    ):
        assert client.post("/agent/chat", params={"prompt": "hello"}).status_code == 503
        discovery.assert_not_called()
