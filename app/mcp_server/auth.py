import json
from contextlib import contextmanager
from uuid import UUID

from psycopg.rows import dict_row

from app.mcp_server.config import SUPABASE_URL, SUPABASE_KEY
from app.mcp_server.database import get_connection
from app.mcp_server.supabase_client import create_client

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


def verified_user_id(mcp) -> UUID:
    request = mcp.get_context().request_context.request
    if request is None:
        raise PermissionError("Authentication required")
    parts = request.headers.get("authorization", "").split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise PermissionError("Authentication required")
    try:
        response = supabase.auth.get_user(parts[1])
        return UUID(str(response.user.id))
    except Exception:
        raise PermissionError("Unable to verify access token") from None


@contextmanager
def authorized(mcp, *, roles=(), employee_code=None, employee_id=None):
    """Verify the HTTP caller and check permissions in the tool's transaction."""
    user_id = verified_user_id(mcp)
    with get_connection() as conn:
        conn.row_factory = dict_row
        employee = conn.execute(
            """
            SELECT e.id, e.employee_code, e.auth_user_id, r.name AS role
            FROM public.employees AS e
            JOIN public.roles AS r ON r.id = e.role_id
            WHERE e.auth_user_id = %s AND e.is_active
            FOR SHARE OF e, r
            """,
            (user_id,),
        ).fetchone()
        if not employee:
            raise PermissionError("Active employee account required")
        if roles and employee["role"] not in roles:
            raise PermissionError("Access denied")
        if employee["role"] != "hr_admin":
            if employee_code is not None and employee_code != employee["employee_code"]:
                raise PermissionError("Access denied")
            if employee_id is not None and employee_id != str(employee["id"]):
                raise PermissionError("Access denied")
        yield conn, employee


@contextmanager
def self_service(mcp):
    """Apply Supabase RLS only for this transaction, using the verified subject."""
    user_id = verified_user_id(mcp)
    claims = json.dumps({"sub": str(user_id), "role": "authenticated"})
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SET LOCAL ROLE authenticated")
        cur.execute("SELECT set_config('request.jwt.claims', %s, true)", (claims,))
        cur.execute(
            """SELECT id, employee_code, full_name, email, designation, joining_date, is_active
               FROM public.employees WHERE auth_user_id = %s AND is_active""",
            (user_id,),
        )
        employee = cur.fetchone()
        if not employee:
            raise PermissionError("Active employee account required")
        yield cur, employee
