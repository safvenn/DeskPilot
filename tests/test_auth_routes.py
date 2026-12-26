import json
from unittest.mock import MagicMock
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg.errors import ForeignKeyViolation, UniqueViolation
from supabase_auth.errors import AuthApiError

from app.auth.services import authentication as registration
from app.auth import dependencies as security
from app.auth.routes import auth_routes
from app.auth.dependencies import get_current_user


BODY = dict(email="staff@example.com", password="sample-password", full_name="Test Employee",
            employee_code="EMP001", department_id=str(uuid4()), joining_date="2026-12-25",
            designation="Engineer")
EMPLOYEE_ID = uuid4()
USER_ID = str(uuid4())


@pytest.fixture
def api(monkeypatch):
    app = FastAPI()
    app.include_router(auth_routes.router)
    app.dependency_overrides[get_current_user] = lambda: {"role": "hr_admin"}
    connect = MagicMock()
    conn = connect.return_value.__enter__.return_value
    conn.execute.return_value.fetchone.return_value = (EMPLOYEE_ID,)
    conn.execute.return_value.rowcount = 1
    monkeypatch.setattr(registration, "get_connection", connect)
    monkeypatch.setattr(registration, "SUPABASE_URL", "https://example.com")
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_secret_fake")
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(200, json=dict(
            id=USER_ID, app_metadata={}, user_metadata={}, aud="authenticated",
            created_at="2026-01-01T00:00:00Z", email=BODY["email"],
        ))

    client = TestClient(app)
    real_client = httpx.Client
    monkeypatch.setattr(registration, "httpx", MagicMock(
        Client=lambda **kwargs: real_client(transport=httpx.MockTransport(respond), **kwargs),
        HTTPError=httpx.HTTPError,
    ))
    return client, conn, calls


@pytest.mark.parametrize("role", [None, "employee", "it_admin", "manager"])
def test_hr_only(api, role):
    client, conn, calls = api
    if role:
        client.app.dependency_overrides[get_current_user] = lambda: {"role": role}
    else:
        client.app.dependency_overrides.clear()
    response = client.post("/auth/register", json=BODY)
    assert response.status_code == (403 if role else 401)
    conn.execute.assert_not_called()
    assert not calls


@pytest.mark.parametrize("row,status", [
    (None, 403), (("employee",), 403), (("hr_admin",), 201),
])
def test_registration_checks_active_database_role(api, monkeypatch, row, status):
    client, conn, calls = api
    client.app.dependency_overrides.clear()
    auth = MagicMock()
    auth.get_user.return_value.user.id = USER_ID
    auth.get_user.return_value.user.user_metadata = {"role": "hr_admin"}
    monkeypatch.setattr(security, "create_client", lambda *_: MagicMock(auth=auth))
    connect = MagicMock()
    lookup = connect.return_value.__enter__.return_value.execute
    lookup.return_value.fetchone.return_value = row
    monkeypatch.setattr(security, "get_connection", connect)
    response = client.post("/auth/register", json=BODY, headers={"Authorization": "Bearer test"})
    assert response.status_code == status
    auth.get_user.assert_called_once_with("test")
    assert lookup.call_args.args[1] == (USER_ID,)
    if status == 403:
        conn.execute.assert_not_called()
        assert not calls


def test_hr_registration(api):
    client, conn, calls = api
    response = client.post("/auth/register", json=BODY)
    assert response.status_code == 201, response.text
    assert response.json() == dict(id=str(EMPLOYEE_ID), employee_code="EMP001", role="employee")
    assert len(calls) == 1
    assert calls[0].url.path == "/auth/v1/admin/users"
    assert calls[0].headers["apikey"] == "sb_secret_fake"
    payload = json.loads(calls[0].content)
    assert payload["email"] == BODY["email"] and payload["password"] == BODY["password"]
    assert payload["email_confirm"] is True
    insert, link = conn.execute.call_args_list
    assert "r.name = 'employee'" in insert.args[0]
    assert BODY["password"] not in insert.args[1]
    assert tuple(map(str, link.args[1])) == (USER_ID, str(EMPLOYEE_ID))


@pytest.mark.parametrize("change", [dict(role="hr_admin"), dict(role_id=str(uuid4())),
                                    dict(password="t9@x"), dict(email="bad"), dict(full_name=" "),
                                    dict(joining_date=0), dict(designation="bad\x00text")])
def test_invalid_registration(api, change):
    client, conn, calls = api
    response = client.post("/auth/register", json={**BODY, **change})
    assert response.status_code == 422
    assert change.get("password", BODY["password"]) not in response.text
    conn.execute.assert_not_called()
    assert not calls


@pytest.mark.parametrize("error,status", [(UniqueViolation(), 409), (ForeignKeyViolation(), 422)])
def test_invalid_employee_skips_auth_creation(api, error, status):
    client, conn, calls = api
    conn.execute.side_effect = error
    assert client.post("/auth/register", json=BODY).status_code == status
    assert not calls


def test_failed_link_removes_new_login(api):
    client, conn, calls = api
    conn.execute.return_value.rowcount = 0
    assert client.post("/auth/register", json=BODY).status_code == 503
    conn.rollback.assert_called_once()
    assert [r.method for r in calls] == ["POST", "DELETE"]
    assert calls[1].url.path == f"/auth/v1/admin/users/{USER_ID}"


def test_missing_admin_key(api, monkeypatch):
    for name in ("SUPABASE_SECRET_KEY", "SUPABASE_SERVICE_ROLE_KEY"):
        monkeypatch.delenv(name, raising=False)
    client, conn, calls = api
    assert client.post("/auth/register", json=BODY).status_code == 503
    conn.execute.assert_not_called()
    assert not calls


def test_existing_auth_account_is_untouched(api, monkeypatch):
    client, conn, _ = api
    factory = MagicMock()
    monkeypatch.setattr(registration, "_auth_admin", factory)
    admin = factory.return_value.__enter__.return_value
    admin.create_user.side_effect = AuthApiError("duplicate", "email_exists", 422)
    response = client.post("/auth/register", json=BODY)
    assert response.status_code == 409
    assert conn.execute.call_count == 1
    admin.delete_user.assert_not_called()


def test_login_json(api, monkeypatch):
    client, _, _ = api
    login = MagicMock()
    monkeypatch.setattr(auth_routes, "create_client", lambda *_: login)
    sign_in = login.auth.__enter__.return_value.sign_in_with_password
    sign_in.return_value.session.access_token = "example"
    body = {k: BODY[k] for k in ("email", "password")}
    assert client.post("/auth/login", params=body).status_code == 422
    assert client.post("/auth/login", json=body).json() == dict(access_token="example", token_type="bearer")
    sign_in.side_effect = AuthApiError("invalid", "invalid_credentials", 400)
    assert client.post("/auth/login", json=body).status_code == 401
    sign_in.side_effect = AuthApiError("limited", "over_request_rate_limit", 429)
    assert client.post("/auth/login", json=body).status_code == 429


@pytest.mark.parametrize("status", [401, 429])
def test_registration_token_failure(api, monkeypatch, status):
    client, conn, calls = api
    client.app.dependency_overrides.clear()
    supabase = MagicMock()
    supabase.auth.get_user.side_effect = AuthApiError("internal details", None, status)
    monkeypatch.setattr(security, "create_client", lambda *_: supabase)
    response = client.post("/auth/register", json=BODY, headers={"Authorization": "Bearer test"})
    assert response.status_code == status
    if status == 401:
        assert response.headers["www-authenticate"] == "Bearer"
    assert "internal details" not in response.text
    supabase.auth.__exit__.assert_called_once()
    conn.execute.assert_not_called()
    assert not calls


def test_registration_rate_limit(api, monkeypatch):
    client, conn, _ = api
    factory = MagicMock()
    monkeypatch.setattr(registration, "_auth_admin", factory)
    admin = factory.return_value.__enter__.return_value
    admin.create_user.side_effect = AuthApiError("limited", "over_request_rate_limit", 429)
    assert client.post("/auth/register", json=BODY).status_code == 429
    assert conn.execute.call_count == 1
    admin.delete_user.assert_not_called()
