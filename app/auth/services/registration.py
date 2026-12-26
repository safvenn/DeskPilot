import logging

import httpx
from fastapi import HTTPException
from psycopg import Error as DatabaseError
from psycopg.errors import ForeignKeyViolation, UniqueViolation
from supabase_auth.errors import AuthApiError, AuthError

from app.auth.providers.supabase import create_login
from app.auth.repositories.employees import insert_employee, link_login
from app.auth.schemas.auth_schema import EmployeeResponse, RegisterRequest

logger = logging.getLogger("app.auth.registration")


def register_employee(data: RegisterRequest, auth_admin, get_connection) -> EmployeeResponse:
    email = data.email.lower()
    try:
        with auth_admin() as admin, get_connection() as conn:
            # Validate employee constraints before creating an external account.
            row = insert_employee(conn, data, email)
            if not row:
                raise HTTPException(503, "Employee role is not configured")
            employee = EmployeeResponse(id=row[0], employee_code=data.employee_code)
            result = create_login(admin, email, data.password)
            if not result.user:
                raise HTTPException(503, "Could not create employee login")
            user_id = result.user.id
            try:
                updated = link_login(conn, user_id, employee.id)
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
