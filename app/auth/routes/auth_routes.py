from fastapi import APIRouter, Depends

from app.auth.routes.validation import AuthRoute
from app.auth.schemas.auth_schema import (
    EmployeeResponse, LoginRequest, LoginResponse, RegisterRequest,
)
from app.auth.dependencies import get_current_user, require_hr_admin
from app.auth.services.authentication import authenticate, register_employee
from app.mcp_server.supabase_client import create_client


router = APIRouter(tags=["auth"], prefix="/auth", route_class=AuthRoute)


@router.get("/me")
def current_role(user=Depends(get_current_user)) -> dict[str, str]:
    return {"role": user["role"]}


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
    return authenticate(data, create_client)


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
