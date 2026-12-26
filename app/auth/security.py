

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from supabase import AuthApiError

from app.mcp_server.config import SUPABASE_URL, SUPABASE_KEY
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

    
    return {
        "user":response.user,
        "token":token}
