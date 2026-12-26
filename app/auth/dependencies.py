from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.services.authentication import resolve_user
from app.mcp_server.database import get_connection
from app.mcp_server.supabase_client import create_client

security = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    return resolve_user(credentials.credentials, create_client, get_connection)


def require_hr_admin(user=Depends(get_current_user)):
    if user.get("role") != "hr_admin":
        raise HTTPException(status_code=403, detail="HR admin access required")
