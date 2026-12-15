from typing import Annotated, Literal
from pydantic import BaseModel, EmailStr, Field, StringConstraints

NameStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
PasswordSignupStr = Annotated[str, StringConstraints(min_length=10, max_length=128)]


class SignupRequest(BaseModel):
    fname: NameStr
    lname: NameStr
    email: Annotated[EmailStr, Field(max_length=255)]
    password: PasswordSignupStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class RefreshRequest(BaseModel):
    refresh_token: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class LogoutRequest(BaseModel):
    refresh_token: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["Bearer"] = "Bearer"
    expires_in: int
