import httpx
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg import Error as DatabaseError
from supabase_auth.errors import AuthApiError, AuthError

from app.mcp_server.config import SUPABASE_URL, SUPABASE_KEY
from app.mcp_server.database import get_connection
from app.mcp_server.supabase_client import create_client

security = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    token = credentials.credentials
    try:
        supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
        with supabase.auth:
            response = supabase.auth.get_user(token)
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


def require_hr_admin(user=Depends(get_current_user)):
    if user.get("role") != "hr_admin":
        raise HTTPException(status_code=403, detail="HR admin access required")
