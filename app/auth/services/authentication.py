import httpx
from fastapi import HTTPException
from psycopg import Error as DatabaseError
from supabase_auth.errors import AuthApiError, AuthError

from app.auth.providers.supabase import sign_in, verify_token
from app.auth.repositories.employees import active_role
from app.auth.schemas.auth_schema import LoginRequest, LoginResponse
import os

from app.auth.providers.supabase import admin_client, sign_in, verify_token
from app.auth.repositories.employees import active_role
from app.auth.schemas.auth_schema import EmployeeResponse, LoginRequest, LoginResponse, RegisterRequest
from app.auth.services import registration
from app.mcp_server.config import SUPABASE_KEY, SUPABASE_URL
from app.mcp_server.database import get_connection


def authenticate(data: LoginRequest, create_client) -> LoginResponse:
    try:
        supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
        response = sign_in(supabase, data)
    except AuthApiError as exc:
        if exc.status == 429:
            raise HTTPException(429, "Too many login attempts") from None
        if exc.status in (400, 401, 403):
            raise HTTPException(401, "Invalid credentials") from None
        raise HTTPException(503, "Authentication unavailable") from None
    except (AuthError, httpx.HTTPError):
        raise HTTPException(503, "Authentication unavailable") from None

    if not response or not response.session:
        raise HTTPException(401, "Invalid credentials")
    return LoginResponse(access_token=response.session.access_token)


def resolve_user(token, create_client, get_connection):
    try:
        supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
        response = verify_token(supabase, token)
    except AuthApiError as e:
        if e.status == 429:
            raise HTTPException(429, "Too many authentication requests") from None
        if e.status in (400, 401, 403):
            raise HTTPException(401, "Invalid or expired token", headers={"WWW-Authenticate": "Bearer"}) from None
        raise HTTPException(503, "Authentication unavailable") from None
    except (AuthError, httpx.HTTPError):
        raise HTTPException(503, "Authentication unavailable") from None

    if not response or not response.user:
        raise HTTPException(401, "Invalid token", headers={"WWW-Authenticate": "Bearer"})

    # DeskPilot roles are assigned to employees, separate from Supabase's auth role.
    try:
        with get_connection() as conn:
            row = active_role(conn, response.user.id)
    except DatabaseError:
        raise HTTPException(503, "Employee role lookup unavailable") from None

    if not row or not row[0]:
        raise HTTPException(403, "Active employee account with a role required")

    return {"user": response.user, "token": token, "role": row[0]}


def _auth_admin():
    key = os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not key:
        raise HTTPException(503, "Employee registration is not configured")
    return admin_client(SUPABASE_URL, key, httpx.Client)


def register_employee(data: RegisterRequest) -> EmployeeResponse:
    return registration.register_employee(data, _auth_admin, get_connection)
