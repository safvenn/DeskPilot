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


def test_submissions(session, monkeypatch):
    monkeypatch.delenv("SLACK_TICKET_WEBHOOK_URL", raising=False)
    _, cur = session
    cur.fetchone.return_value["ticket_number"] = 1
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


def test_profile_omits_private_values(session):
    _, cur = session
    cur.fetchone.return_value.update(full_name="Casey Example", employee_code="E102",
                                     email="raw@example.org", designation="Analyst",
                                     joining_date="2025-01-15", is_active=True)
    result = str(call("get_employee_details"))
    assert "Analyst" in result
    for value in ("Casey Example", "raw@example.org", "E102", "2025-01-15"):
        assert value not in result


def test_optional_slack_notice_after_ticket_commit(session, monkeypatch):
    from app.mcp_server import slack

    _, cur = session
    cur.fetchone.return_value.update(ticket_number=42)
    transport = MagicMock()
    monkeypatch.setattr(slack.http.client, "HTTPSConnection", transport)
    monkeypatch.setenv("SLACK_TICKET_WEBHOOK_URL", "https://hooks.slack.com/services/test/demo/fake")
    client = transport.return_value
    client.getresponse.return_value.status = 200
    client.getresponse.return_value.read.return_value = b"ok"
    result = call("create_ticket", title="Private", description="demo@example.org", category="IT")
    assert "sent" in str(result)
    payload = client.request.call_args.args[2]
    assert "IT ticket #42" in payload and "Private" not in payload and "example.org" not in payload
    client.request.side_effect = TimeoutError()
    assert slack.notify_ticket(42, "IT", "medium") == "failed"
    monkeypatch.delenv("SLACK_TICKET_WEBHOOK_URL")
    assert slack.notify_ticket(42, "IT", "medium") == "disabled"
    assert client.request.call_count == 2
