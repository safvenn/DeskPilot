from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app.agent.schemas.response import ChatResponse
from app.auth.dependencies import get_current_user
from app.main import app
from app.voice.routes import voice_routes


@pytest.fixture
def identity(monkeypatch):
    user = {"role": "employee", "user": SimpleNamespace(id=uuid4()), "token": "private"}
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)
    return user


def test_me_requires_credentials():
    assert TestClient(app).get("/auth/me").status_code == 401


def test_role_and_admin_routes(identity):
    client = TestClient(app)
    assert client.get("/auth/me").json() == {"role": "employee"}
    for method, path in [("GET", "/file/show"), ("POST", "/file/upload"),
                         ("DELETE", "/file/delete"), ("GET", "/file/search"),
                         ("POST", "/auth/register")]:
        assert client.request(method, path).status_code == 403
    identity["role"] = "hr_admin"
    assert client.get("/auth/me").json() == {"role": "hr_admin"}


def test_thread_is_scoped_to_identity(identity, monkeypatch):
    graph = SimpleNamespace(checkpointer=None, aget_state=AsyncMock(return_value=SimpleNamespace(interrupts=[])))
    monkeypatch.setattr(app.state, "graph", graph, raising=False)
    monkeypatch.setattr(app.state, "chat_locks", {}, raising=False)
    client = TestClient(app)
    for _ in range(2):
        identity["user"].id = uuid4()
        for headers in ({}, {"X-Conversation-ID": str(uuid4())}):
            assert client.get("/agent/pending", headers=headers).status_code == 200
            graph.aget_state.assert_awaited_with({"configurable": {"thread_id": str(identity["user"].id)}})


def test_voice_and_text_thread(identity, monkeypatch):
    for key, value in [("graph", object()), ("retriever", object()), ("chat_locks", {})]:
        monkeypatch.setattr(app.state, key, value, raising=False)
    chat = AsyncMock(return_value=ChatResponse(answer="Validated"))
    speech = AsyncMock(return_value=b"mp3")
    monkeypatch.setattr(voice_routes, "transcribe", AsyncMock(return_value="question"))
    monkeypatch.setattr(voice_routes, "generate_speech", speech)
    monkeypatch.setattr(voice_routes, "run_chat", chat)
    monkeypatch.setattr("app.agent.routes.agent_routes.run_chat", chat)
    monkeypatch.setattr("app.agent.routes.approval_routes.run_chat", chat)
    client = TestClient(app)
    assert client.post("/agent/chat", json={"message": "question"}).json()["answer"] == "Validated"
    files = {"audio": ("voice.wav", b"wav")}
    assert client.post("/voice/chat", files=files).json()["audio"] == "bXAz"
    speech.assert_awaited_once_with("Validated")
    assert chat.await_count == 2
    for call in chat.await_args_list:
        assert call.kwargs["prompt"] == "question"
        assert call.kwargs["user"] == identity
    decision = {"approval_id": "one", "decision": "approve"}
    assert client.post("/voice/resume", json=decision).json()["audio"] == "bXAz"
    assert chat.await_args.kwargs["prompt"].approval_id == "one"
    speech.side_effect = httpx.ConnectError("unavailable")
    assert client.post("/voice/chat", files=files).json()["speech_failed"] is True
