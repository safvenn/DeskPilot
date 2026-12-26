from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg import Error as DatabaseError
from supabase import AuthApiError

from app.mcp_server.config import SUPABASE_URL, SUPABASE_KEY
from app.mcp_server.database import get_connection
from app.mcp_server.supabase_client import create_client

security = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    token = credentials.credentials
    supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

    try:
        response = supabase.auth.get_user(token)
    except AuthApiError as e:
        if e.status in (400, 401, 403):
            raise HTTPException(401, "Invalid or expired token")
        raise HTTPException(503, "Authentication unavailable")

    if not response.user:
        raise HTTPException(401, "Invalid token")

    # DeskPilot roles are assigned to employees, separate from Supabase's auth role.
    try:
        with get_connection() as conn:
            row = conn.execute(
                """
                SELECT r.name
                FROM public.employees AS e
                JOIN public.roles AS r ON r.id = e.role_id
                WHERE e.auth_user_id = %s AND e.is_active
                """,
                (response.user.id,),
            ).fetchone()
    except DatabaseError:
        raise HTTPException(503, "Employee role lookup unavailable") from None

    if not row or not row[0]:
        raise HTTPException(403, "Active employee account with a role required")

    return {"user": response.user, "token": token, "role": row[0]}
