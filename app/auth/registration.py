import logging
import os

import httpx
from fastapi import HTTPException
from psycopg import Error as DatabaseError
from psycopg.errors import ForeignKeyViolation, UniqueViolation
from supabase_auth import SyncSupabaseAuthAdmin
from supabase_auth.errors import AuthApiError, AuthError
from supabase_auth.types import AdminUserAttributes
from supabase_utils.http.adapters.httpx import HttpxSession

from app.auth.schemas.auth_schema import EmployeeResponse, RegisterRequest
from app.mcp_server.config import SUPABASE_URL
from app.mcp_server.database import get_connection

logger = logging.getLogger(__name__)


def _auth_admin():
    key = os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not key:
        raise HTTPException(503, "Employee registration is not configured")
    headers = {"apikey": key}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    return SyncSupabaseAuthAdmin(
        url=f"{SUPABASE_URL.rstrip('/')}/auth/v1",
        http_session=HttpxSession(httpx.Client(timeout=10)),
        default_headers=headers,
    )


def register_employee(data: RegisterRequest) -> EmployeeResponse:
    email = data.email.lower()
    try:
        with _auth_admin() as admin, get_connection() as conn:
            # Validate employee constraints before creating an external account.
            row = conn.execute(
                """
                INSERT INTO public.employees
                    (employee_code, full_name, email, department_id, role_id,
                     designation, joining_date, manager_id)
                SELECT %s, %s, %s, %s, r.id, %s, %s, %s
                FROM public.roles AS r WHERE r.name = 'employee'
                RETURNING id
                """,
                (data.employee_code, data.full_name, email, data.department_id,
                 data.designation, data.joining_date, data.manager_id),
            ).fetchone()
            if not row:
                raise HTTPException(503, "Employee role is not configured")
            employee = EmployeeResponse(id=row[0], employee_code=data.employee_code)
            result = admin.create_user(AdminUserAttributes(
                email=email, password=data.password.get_secret_value(), email_confirm=True
            ))
            if not result.user:
                raise HTTPException(503, "Could not create employee login")
            user_id = result.user.id
            try:
                updated = conn.execute(
                    "UPDATE public.employees SET auth_user_id = %s WHERE id = %s",
                    (user_id, employee.id),
                )
                if updated.rowcount != 1:
                    raise HTTPException(503, "Could not link employee login")
            except (DatabaseError, HTTPException):
                # Only compensate a failed link, never an uncertain commit.
                conn.rollback()
                try:
                    admin.delete_user(str(user_id))
                except (AuthError, httpx.HTTPError):
                    logger.error("Failed to remove unlinked employee login")
                raise
            return employee
    except UniqueViolation:
        raise HTTPException(409, "Employee code or email already registered") from None
    except ForeignKeyViolation:
        raise HTTPException(422, "Invalid department or manager") from None
    except AuthError as exc:
        if isinstance(exc, AuthApiError) and exc.status == 429:
            raise HTTPException(429, "Too many authentication requests") from None
        if exc.code in ("email_exists", "user_already_exists"):
            raise HTTPException(409, "Email already registered") from None
        if exc.code in ("weak_password", "validation_failed"):
            raise HTTPException(422, "Invalid email or password") from None
        raise HTTPException(503, "Employee registration unavailable") from None
    except (DatabaseError, httpx.HTTPError):
        raise HTTPException(503, "Employee registration unavailable") from None
