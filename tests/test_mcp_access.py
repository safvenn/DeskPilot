import asyncio
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from mcp.server.fastmcp import FastMCP
from starlette.testclient import TestClient

from app.mcp_server import auth
from app.mcp_server.mcp_server import mcp
from app.mcp_server.tools.department import department_tools
from app.mcp_server.tools.leave import leave_tools
from app.mcp_server.tools.tickets import ticket_tools


@pytest.fixture
def session(monkeypatch):
    client, connect = MagicMock(), MagicMock()
    monkeypatch.setattr(auth, "supabase", client)
    monkeypatch.setattr(auth, "get_connection", connect)
    user = uuid4()
    client.auth.get_user.return_value.user.id = user
    conn = connect.return_value.__enter__.return_value
    actor = dict(id=uuid4(), auth_user_id=user, employee_code="A", role="employee")
    conn.execute.return_value.fetchone.return_value = actor
    conn.execute.return_value.fetchall.return_value = []
    return actor, conn, client


def test_http_identity(session):
    actor, conn, client = session
    headers = {"accept": "application/json, text/event-stream"}
    args = {"employee_id": "A"}
    body = dict(jsonrpc="2.0", id=1, method="tools/call",
                params=dict(name="get_employee_details", arguments=args))
    with TestClient(mcp.streamable_http_app(), base_url="http://localhost:8001") as http:
        def call():
            return http.post("/mcp", json=body, headers=headers).text

        assert "Authentication required" in call()
        conn.execute.assert_not_called()
        headers["Authorization"] = "Bearer sample"
        client.auth.get_user.side_effect = ValueError()
        assert "Unable to verify" in call()
        conn.execute.assert_not_called()
        client.auth.get_user.side_effect = None
        conn.execute.return_value.fetchone.return_value = None
        assert "Active employee account required" in call()
        conn.execute.return_value.fetchone.return_value = actor
        assert "employee_code" in call()
        client.auth.get_user.assert_called_with("sample")
        assert conn.execute.call_args_list[-2].args[1] == (actor["auth_user_id"],)
        args.update(employee_id="B", auth_user_id=str(uuid4()))
        assert "Access denied" in call()
        del args["auth_user_id"]
        actor["role"] = "hr_admin"
        assert "employee_code" in call()


@pytest.fixture
def invoke(session, monkeypatch):
    server = FastMCP("Access tests")
    for register in (department_tools, leave_tools, ticket_tools):
        register(server)
    context = MagicMock()
    context.request_context.request.headers = {"authorization": "Bearer sample"}
    monkeypatch.setattr(server, "get_context", lambda: context)
    return lambda name, **args: asyncio.run(server.call_tool(name, args))


@pytest.mark.parametrize("name,args", [
    ("get_leave_history", dict(employee_id="B")),
    ("get_leave_balance", dict(employee_id="B")),
    ("get_leave_status", dict(employee_id=str(uuid4()))),
    ("apply_leave", dict(employee_id="B", leave_type="Sick", start_date="2026-01-01", end_date="2026-01-01")),
    ("get_leave_requests", dict(status="pending")),
    ("update_leave_status", dict(leave_id=str(uuid4()), status="approved")),
    ("get_department_details", dict(department_id=str(uuid4()))),
    ("get_all_tickets", {}),
    ("update_ticket_status", dict(ticket_id=str(uuid4()), status="closed")),
])
def test_employee_denied(session, invoke, name, args):
    with pytest.raises(Exception, match="Access denied"):
        invoke(name, **args)
    assert session[1].execute.call_count == 1


def test_ticket_scope(session, invoke):
    actor, conn, _ = session
    invoke("get_my_tickets")
    sql, params = conn.execute.call_args.args
    assert "AND NOT c.is_internal" in sql
    assert params == (actor["auth_user_id"],)
    actor["role"] = "it_admin"
    with pytest.raises(Exception, match="Access denied"):
        invoke("get_by_category", category="HR")
    invoke("get_by_category", category="IT")
    invoke("update_ticket_status", ticket_id=str(uuid4()), status="closed")
    sql, params = conn.execute.call_args.args
    assert "category = 'IT' OR %s = 'hr_admin'" in sql
    assert params[-1] == "it_admin"
