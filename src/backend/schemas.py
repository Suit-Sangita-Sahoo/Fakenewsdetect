import re
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

Password = Annotated[str, StringConstraints(min_length=12, max_length=128)]
NAME = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


def validate_password_strength(value: str) -> str:
    checks = (
        re.search(r"[a-z]", value),
        re.search(r"[A-Z]", value),
        re.search(r"\d", value),
        re.search(r"[^A-Za-z0-9]", value),
    )
    if not all(checks):
        raise ValueError("Password must include lowercase, uppercase, a number, and a symbol")
    return value


class SignupRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    email: EmailStr
    password: Password
    name: NAME

    @field_validator("password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        return validate_password_strength(value)


class LoginRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    email: EmailStr
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class UserResponse(BaseModel):
    id: str
    email: EmailStr
    name: str


class ErrorDetails(BaseModel):
    code: str
    message: str
    details: list[dict[str, str]] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    error: ErrorDetails
