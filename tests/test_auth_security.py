from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from psycopg import OperationalError

from app.auth import dependencies as security


@pytest.fixture
def identity(monkeypatch):
    client, connect = MagicMock(), MagicMock()
    monkeypatch.setattr(security, "create_client", lambda *_: client)
    monkeypatch.setattr(security, "get_connection", connect)
    user = SimpleNamespace(id=str(uuid4()), role="authenticated", user_metadata={"role": "hr_admin"})
    client.auth.get_user.return_value.user = user
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="test-token")
    return credentials, client, connect


@pytest.mark.parametrize("role", ["employee", "it_admin", "hr_admin"])
def test_verified_employee_role(identity, role):
    credentials, client, connect = identity
    user = client.auth.get_user.return_value.user
    conn = connect.return_value.__enter__.return_value
    conn.execute.return_value.fetchone.return_value = (role,)
    result = security.get_current_user(credentials)
    client.auth.get_user.assert_called_once_with("test-token")
    sql, params = conn.execute.call_args.args
    assert "e.is_active" in sql and params == (user.id,)
    assert result == {"user": user, "token": "test-token", "role": role}


def test_unverified_identity_skips_role_lookup(identity):
    credentials, client, connect = identity
    client.auth.get_user.return_value.user = None
    with pytest.raises(HTTPException) as error:
        security.get_current_user(credentials)
    assert error.value.status_code == 401
    connect.assert_not_called()


def test_missing_active_role_is_denied(identity):
    credentials, _, connect = identity
    connect.return_value.__enter__.return_value.execute.return_value.fetchone.return_value = None
    with pytest.raises(HTTPException) as error:
        security.get_current_user(credentials)
    assert error.value.status_code == 403


def test_database_failure_does_not_grant_access(identity):
    credentials, _, connect = identity
    connect.side_effect = OperationalError("internal details")
    with pytest.raises(HTTPException) as error:
        security.get_current_user(credentials)
    assert error.value.status_code == 503
    assert "internal details" not in error.value.detail
