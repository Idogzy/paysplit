
"""Request schemas for registration, login, and password recovery."""

from pydantic import BaseModel, EmailStr, Field, SecretStr


class RegisterRequest(BaseModel):
    """Validated account registration details."""

    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8)


class LoginRequest(BaseModel):
    """Credentials submitted to sign in."""

    email: EmailStr
    password: str


class PasswordResetRequest(BaseModel):
    """Email address for requesting a password reset."""

    email: EmailStr


class PasswordUpdateRequest(BaseModel):
    """Recovery credentials and replacement password."""

    access_token: SecretStr
    refresh_token: SecretStr
    new_password: SecretStr = Field(min_length=8)
