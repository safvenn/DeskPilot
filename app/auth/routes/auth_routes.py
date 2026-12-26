from fastapi import APIRouter, Depends,HTTPException
from fastapi.responses import JSONResponse
from app.mcp_server.supabase_client import create_client
from app.mcp_server.config import SUPABASE_URL, SUPABASE_KEY
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


router = APIRouter(tags=["auth"], prefix="/auth")

@router.post("/login")
def login(email: str, password: str):
    """Authenticate user and return access token."""
    
    response = supabase.auth.sign_in_with_password({"email": email, "password": password})
    
    if not response.session:
        return HTTPException(status_code=401, detail="Invalid credentials")
    return {"access_token": response.session.access_token, "token_type": "bearer"}
