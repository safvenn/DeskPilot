import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from supabase_auth.errors import AuthApiError, AuthError
from supabase_auth.types import SignInWithPassword

from app.auth.registration import register_employee
from app.auth.schemas.auth_schema import (
    EmployeeResponse, LoginRequest, LoginResponse, RegisterRequest,
)
from app.auth.security import require_hr_admin
from app.mcp_server.config import SUPABASE_KEY, SUPABASE_URL
from app.mcp_server.supabase_client import create_client


class AuthRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle(request):
            try:
                return await handler(request)
            except RequestValidationError as exc:
                # FastAPI can include the whole credentials body in validation errors.
                errors = [
                    {key: error[key] for key in ("loc", "msg", "type")}
                    for error in exc.errors()
                ]
                raise HTTPException(422, errors) from None

        return handle


router = APIRouter(tags=["auth"], prefix="/auth", route_class=AuthRoute)


@router.post(
    "/login",
    response_model=LoginResponse,
    responses={
        401: {"description": "Invalid credentials"},
        429: {"description": "Too many login attempts"},
        503: {"description": "Authentication unavailable"},
    },
)
def login(data: LoginRequest) -> LoginResponse:
    try:
        supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
        with supabase.auth as auth:
            response = auth.sign_in_with_password(
                SignInWithPassword.email(data.email, data.password.get_secret_value())
            )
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


@router.post(
    "/register",
    summary="Register a new employee",
    status_code=201,
    response_model=EmployeeResponse,
    dependencies=[Depends(require_hr_admin)],
    responses={
        401: {"description": "Missing or invalid bearer token"},
        403: {"description": "Active HR administrator required"},
        409: {"description": "Employee code or email already registered"},
        422: {"description": "Invalid employee details, department, manager, or credentials"},
        429: {"description": "Too many authentication requests"},
        503: {"description": "Registration unavailable"},
    },
)
def register(data: RegisterRequest) -> EmployeeResponse:
    """Use an active HR administrator's bearer token from `POST /auth/login`.

    Creates an employee record and a confirmed Supabase login. The server
    assigns the `employee` role. Supplying `role` or `role_id` is rejected.
    Omit `manager_id` if the employee has no manager.
    """
    return register_employee(data)
