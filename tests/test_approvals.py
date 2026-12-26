import asyncio
import os
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4
from weakref import WeakValueDictionary

import pytest
from fastapi import FastAPI, Header
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

from app.agent.core.graph import build_graph
from app.agent.memory.postgres import postgres_memory
from app.agent.routes.agent_routes import router as chat_router
from app.agent.routes.approval_routes import router as approval_router
from app.agent.schemas.approval import ApprovalDecision
from app.agent.schemas.response import StructuredAnswer
from app.agent.services.agent_service import run_chat
from app.auth.dependencies import get_current_user


TICKET = dict(title="VPN", description="Cannot connect", category="IT")
LEAVE = dict(leave_type="Casual", start_date="2027-01-10", end_date="2027-01-12")


def setup_agent(monkeypatch, calls):
    writes = []

    async def discover(token):
        def make_tool(name):
            @tool(name)
            async def execute(title: str = "", description: str = "", category: str = "",
                              priority: str = "", leave_type: str = "", start_date: str = "",
                              end_date: str = "", reason: str | None = None,
                              employee_id: str | None = None, ticket_id: str = "",
                              leave_id: str = "", status: str = "") -> str:
                """Simulate an authenticated write."""
                writes.append((token, name, title))
                return "Submitted"
            return execute
        return [make_tool(name) for name, _ in calls]

    monkeypatch.setattr("app.agent.services.agent_service.get_mcp_tools", discover)
    model = Mock()
    model.bind_tools.return_value.ainvoke = AsyncMock(side_effect=[
        AIMessage(content="", tool_calls=[
            dict(name=name, args=args, id=f"call{i}") for i, (name, args) in enumerate(calls)
        ]),
        AIMessage(content="Submitted"),
    ])
    model.with_structured_output.return_value.ainvoke = AsyncMock(
        return_value=StructuredAnswer(sections=[dict(text="Submitted", source_ids=["S1"])])
    )
    return model, writes


def client_for(model):
    app = FastAPI()
    app.include_router(chat_router)
    app.include_router(approval_router)
    app.state.graph = build_graph(model, InMemorySaver())
    app.state.chat_locks = WeakValueDictionary()
    app.state.retriever = Mock()

    def identity(authorization: str = Header()):
        return {"user": SimpleNamespace(id=authorization.split("-")[0]), "token": authorization}

    app.dependency_overrides[get_current_user] = identity
    return TestClient(app, headers={"Authorization": "alice"})


def test_review_edit_and_replay(monkeypatch, allowed_query):
    model, writes = setup_agent(monkeypatch, [("create_ticket", TICKET)])
    with client_for(model) as client:
        pending = client.post("/agent/chat", params={"prompt": "Open a VPN ticket"}).json()
        assert pending["type"] == "approval_required"
        assert pending["actions"][0]["arguments"]["priority"] == "medium"
        assert client.get("/agent/pending").json() == pending
        assert client.post("/agent/chat", params={"prompt": "yes"}).json() == pending
        assert client.get("/agent/pending", headers={"Authorization": "bob"}).json() is None
        approve = dict(approval_id=pending["approval_id"], decision="approve")
        assert client.post("/agent/resume", json=approve, headers={"Authorization": "bob"}).status_code == 409
        assert client.post("/agent/resume", json={**approve, "changes": TICKET}).status_code == 422
        edit = {**approve, "decision": "edit", "action_id": pending["actions"][0]["action_id"]}
        for bad in ({"role": "hr_admin"}, {"priority": "wrong"}):
            assert client.post("/agent/resume", json={**edit, "changes": bad}).status_code == 422
        edited = client.post("/agent/resume", json={**edit, "changes": {"title": "VPN outage"}}).json()
        assert edited["actions"][0]["arguments"]["title"] == "VPN outage"
        assert edited["approval_id"] != pending["approval_id"]
        assert client.post("/agent/resume", json=approve).status_code == 409
        assert not writes
        assert model.bind_tools.return_value.ainvoke.await_count == 1
        approve["approval_id"] = edited["approval_id"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda _: client.post(
                "/agent/resume", json=approve, headers={"Authorization": "alice-new"}
            ), range(2)))
        assert sorted(r.status_code for r in responses) == [200, 409]
        assert writes == [("alice-new", "create_ticket", "VPN outage")]
        assert client.get("/agent/pending").json() is None
        assert client.post("/agent/resume", json=approve).status_code == 409


def test_pending_approval_masks_pii_without_changing_checkpointed_arguments(monkeypatch, allowed_query):
    description = "Contact safvan@example.org or call +91 98765 43210."
    model, writes = setup_agent(monkeypatch, [
        ("create_ticket", {**TICKET, "description": description}),
    ])
    with client_for(model) as client:
        pending = client.post("/agent/chat", params={"prompt": "Open a support ticket"}).json()
        shown = pending["actions"][0]["arguments"]["description"]
        assert "safvan@example.org" not in shown
        assert "98765 43210" not in shown
        assert "sa****@example.org" in shown
        assert "******3210" in shown
        assert "safvan@example.org" not in client.get("/agent/pending").text

        response = client.post("/agent/resume", json={
            "approval_id": pending["approval_id"], "decision": "approve",
        })
        assert response.status_code == 200
        assert writes == [("alice", "create_ticket", "VPN")]


def test_reject_batch(monkeypatch, allowed_query):
    model, writes = setup_agent(monkeypatch, [
        ("apply_leave", LEAVE),
        ("update_leave_status", dict(leave_id=str(uuid4()), status="approved")),
        ("update_ticket_status", dict(ticket_id=str(uuid4()), status="closed")),
    ])
    with client_for(model) as client:
        pending = client.post("/agent/chat", params={"prompt": "Review these changes"}).json()
        assert len(pending["actions"]) == 3
        assert pending["actions"][0]["duration_days"] == 3
        response = client.post("/agent/resume", json={
            "approval_id": pending["approval_id"], "decision": "reject",
        })
        assert "Cancelled" in response.json()["answer"]
        assert client.get("/agent/pending").json() is None
        assert not writes


def test_mixed_batch_never_executes_a_write_before_confirmation(monkeypatch, allowed_query):
    model, calls = setup_agent(monkeypatch, [("get_leave_balance", {}), ("apply_leave", LEAVE)])
    with client_for(model) as client:
        pending = client.post("/agent/chat", params={"prompt": "Check and submit leave"}).json()
        assert [a["tool"] for a in pending["actions"]] == ["apply_leave"]
        assert not calls
        decision = {"approval_id": pending["approval_id"], "decision": "edit",
                    "action_id": "1", "changes": {"end_date": "2026-12-01"}}
        assert client.post("/agent/resume", json=decision).status_code == 422
        assert not calls
        assert client.post("/agent/resume", json={
            "approval_id": pending["approval_id"], "decision": "approve",
        }).status_code == 200
        assert sorted(c[1] for c in calls) == ["apply_leave", "get_leave_balance"]


@pytest.mark.skipif(not os.getenv("DESKPILOT_TEST_POSTGRES"), reason="Requires isolated local PostgreSQL")
def test_restart_and_approve(monkeypatch, allowed_query):
    async def run():
        url = os.environ["DESKPILOT_TEST_POSTGRES"]
        model, writes = setup_agent(monkeypatch, [("apply_leave", LEAVE)])
        uid = str(uuid4())
        user = {"user": SimpleNamespace(id=uid), "token": "test"}
        async with postgres_memory(url, sslmode="disable") as saver:
            pending = await run_chat(prompt="Submit leave", user=user, graph=build_graph(model, saver),
                                     retriever=Mock(), chat_locks=WeakValueDictionary())
            assert not writes
        async with postgres_memory(url, sslmode="disable") as saver:
            try:
                async with saver.approval_lock(uid) as first:
                    async with saver.approval_lock(uid) as second:
                        assert first and not second
                decision = ApprovalDecision(approval_id=pending.approval_id, decision="approve")
                response = await run_chat(prompt=decision, user=user, graph=build_graph(model, saver),
                                          retriever=Mock(), chat_locks=WeakValueDictionary())
                assert response.citations.tools == ["apply_leave"]
                assert len(writes) == 1
            finally:
                await saver.adelete_thread(uid)
    asyncio.run(run())


def test_text_and_voice_followups_keep_pending_edits_masked(monkeypatch, allowed_query):
    from app.voice.routes import voice_routes

    model, writes = setup_agent(monkeypatch, [
        ("create_ticket", {**TICKET, "description": "Contact demo@example.org"}),
    ])
    monkeypatch.setattr(voice_routes, "transcribe", AsyncMock(return_value="Any update?"))
    speech = AsyncMock()
    monkeypatch.setattr(voice_routes, "generate_speech", speech)
    client = client_for(model)
    client.app.include_router(voice_routes.router)
    with client:
        pending = client.post("/agent/chat", json={"message": "Open a ticket"}).json()
        for email in ("demo@example.org", "other@example.org"):
            assert email not in str(pending)
            assert client.post("/agent/chat", json={"message": "Status?"}).json() == pending
            assert client.post("/voice/chat", files={"audio": ("test.wav", b"audio")}).json() == pending
            assert client.get("/agent/pending").json() == pending
            if email.startswith("demo"):
                pending = client.post("/voice/resume", json={
                    "approval_id": pending["approval_id"], "decision": "edit", "action_id": "0",
                    "changes": {"description": "Contact other@example.org"},
                }).json()
        speech.assert_not_awaited()
        rejected = client.post("/agent/resume", json={
            "approval_id": pending["approval_id"], "decision": "reject"})
        assert rejected.status_code == 200 and "example.org" not in rejected.text
        assert not writes
