import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app.mcp_server import auth
from app.mcp_server.mcp_server import mcp


def call(name, **args):
    return asyncio.run(mcp.call_tool(name, args))


def test_tool_catalog():
    tools = asyncio.run(mcp.list_tools())
    names = {tool.name for tool in tools}
    assert {"get_employee_details", "get_department_details", "list_it_assets",
            "get_leave_history", "apply_leave", "create_ticket", "get_my_tickets"} <= names
    assert names.isdisjoint({"list_leave_types", "get_leave_balances", "list_leave_requests",
                             "submit_leave_request", "list_tickets", "add_ticket_command"})
    for tool in tools:
        assert tool.description
        assert "auth_user_id" not in tool.inputSchema["properties"]


@pytest.fixture
def session(monkeypatch):
    context = MagicMock()
    context.request_context.request = SimpleNamespace(headers={"authorization": "Bearer test"})
    monkeypatch.setattr(mcp, "get_context", lambda: context)
    monkeypatch.setenv("DESKPILOT_ACCESS_TOKEN", "local")
    client = MagicMock()
    client.auth.get_user.return_value.user = SimpleNamespace(id=uuid4())
    monkeypatch.setattr(auth, "supabase", client)
    connect = MagicMock()
    monkeypatch.setattr(auth, "get_connection", connect)
    conn = connect.return_value.__enter__.return_value
    cur = conn.cursor.return_value.__enter__.return_value
    cur.fetchone.return_value = {"id": uuid4(), "employee_code": "A"}
    cur.fetchall.return_value = []
    return context, cur


def test_http_never_uses_stdio_token(session):
    context, cur = session
    context.request_context.request = SimpleNamespace(headers={})
    with pytest.raises(Exception, match="Authentication required"):
        call("get_employee_details")
    cur.execute.assert_not_called()


def test_scoped_queries(session):
    _, cur = session
    for name in ("get_employee_details", "get_leave_types", "get_leave_balance",
                 "get_leave_history", "list_it_assets", "get_my_tickets"):
        cur.reset_mock()
        args = {"include_comments": False} if name == "get_my_tickets" else {}
        call(name, **args)
        statements = cur.execute.call_args_list
        assert statements[0].args[0] == "SET LOCAL ROLE authenticated"
        assert "request.jwt.claims" in statements[1].args[0]
        assert "is_active" in statements[2].args[0]


def test_inactive_employee(session):
    _, cur = session
    cur.fetchone.return_value = None
    with pytest.raises(Exception, match="Active employee account required"):
        call("get_my_tickets", include_comments=False)


def test_submissions(session):
    _, cur = session
    employee_id = cur.fetchone.return_value["id"]
    call("create_ticket", title="Laptop", description="Power issue", category="IT")
    assert cur.execute.call_args.args[1] == (employee_id, "Laptop", "Power issue", "IT", "medium")
    args = dict(leave_type=str(uuid4()), start_date="2027-01-01", reason="Personal")
    call("apply_leave", **args, end_date="2027-01-03")
    params = cur.execute.call_args.args[1]
    assert params[0] == employee_id and params[3] == 3
    assert params[4] == "Personal" and params[5] == args["leave_type"]
    with pytest.raises(Exception, match="End date"):
        call("apply_leave", **args, end_date="2026-12-31")
