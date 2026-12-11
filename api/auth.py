
"""HTTP endpoints for account registration and authentication."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.dependencies import get_db
from models import User
from schemas.auth import (
    LoginRequest,
    RegisterRequest,
    PasswordResetRequest,
    PasswordUpdateRequest
)
from services.auth import (
    login_user,
    register_user,
    request_password_reset,
    update_user_password
)


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    data: RegisterRequest,
    db: AsyncSession = Depends(get_db)
) -> dict[str, str]:
    """Register a Supabase identity and create its PaySplit profile.

    Args:
        data: Validated registration details.
        db: Database session used to persist the profile.

    Returns:
        A message confirming registration.

    Raises:
        HTTPException: If registration fails, no provider user is returned,
            or the profile cannot be saved.
    """
    try:
        response = await register_user(
            data.full_name,
            data.email,
            data.password
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Registration failed. Please check your details."
        )

    supabase_user = response.user

    if supabase_user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Registration failed. No user account was returned."
        )

    db_user = User(
        auth_provider_id=str(supabase_user.id),
        full_name=data.full_name,
        email=data.email
    )

    db.add(db_user)

    try:
        await db.commit()
    except Exception:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not save the user profile."
        )

    return {
        "message": "Registration successful. Please verify your email."
    }



@router.post("/login")
async def login(
    data: LoginRequest
) -> dict:
    """Authenticate a user and return the provider token response.

    Args:
        data: Validated email and password.

    Returns:
        Access and refresh tokens with token type and expiry.

    Raises:
        HTTPException: If authentication fails.
    """
    try:
        response = await login_user(
            data.email,
            data.password
        )
    except Exception as error:
        logger.exception("Login failed")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password."
        ) from error

    return {
        "access_token": response["access_token"],
        "refresh_token": response["refresh_token"],
        "token_type": response["token_type"],
        "expires_in": response["expires_in"]
    }


@router.post("/password-reset")
async def password_reset(
    data: PasswordResetRequest
) -> dict[str, str]:
    """Request a password-recovery email for the submitted address.

    Args:
        data: Validated email address for the recovery request.

    Returns:
        A non-disclosing message describing the recovery request outcome.

    Raises:
        HTTPException: If the recovery request cannot be processed.
    """
    try:
        await request_password_reset(data.email)
    except Exception as error:
        logger.error("Password reset failed: %s", error)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    return {
        "message": "If the account exists, a password reset email will be sent."
    }


@router.post("/password-update")
async def password_update(
    data: PasswordUpdateRequest
) -> dict[str, str]:
    """Set a new password using recovery tokens.

    Args:
        data: Access token, refresh token, and replacement password.

    Returns:
        A message confirming the password update.

    Raises:
        HTTPException: If the recovery session or password update is invalid.
    """
    try:
        await update_user_password(
            access_token=data.access_token.get_secret_value(),
            refresh_token=data.refresh_token.get_secret_value(),
            new_password=data.new_password.get_secret_value()
        )
    except Exception as error:
        logger.error(
            "Password update failed: %s",
            type(error).__name__
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password update failed. Your recovery session may be invalid or expired."
        )

    return {
        "message": "Your password has been updated successfully."
    }
