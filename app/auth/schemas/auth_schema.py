import re
from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, StringConstraints, field_validator


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: SecretStr = Field(min_length=1)


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


RequiredText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, pattern=r"^[^\x00]+$")
]


class RegisterRequest(LoginRequest):
    password: SecretStr = Field(min_length=8)
    employee_code: RequiredText = Field(max_length=20)
    full_name: RequiredText
    department_id: UUID
    designation: RequiredText
    joining_date: date
    manager_id: UUID | None = None

    @field_validator("joining_date", mode="before")
    @classmethod
    def validate_joining_date(cls, value):
        # Pydantic otherwise accepts Unix timestamps as employee start dates.
        if type(value) is date:
            return value
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError("Expected a date in YYYY-MM-DD format")
        return value


class EmployeeResponse(BaseModel):
    id: UUID
    employee_code: str
    role: Literal["employee"] = "employee"
