
from pydantic import BaseModel, EmailStr, Field, SecretStr


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordUpdateRequest(BaseModel):
    access_token: SecretStr
    refresh_token: SecretStr
    new_password: SecretStr = Field(min_length=8)
