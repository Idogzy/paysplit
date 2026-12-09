from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.dependencies import get_db
from models import User
from schemas.auth import LoginRequest, RegisterRequest, PasswordResetRequest
from services.auth import login_user, register_user, request_password_reset


router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    data: RegisterRequest,
    db: AsyncSession = Depends(get_db)
) -> dict[str, str]:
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
) -> dict[str, str | int | None]:
    try:
        response = await login_user(
            data.email,
            data.password
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password."
        )

    session = response.session

    if session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Login failed. Please verify your email."
        )

    return {
        "access_token": session.access_token,
        "refresh_token": session.refresh_token,
        "token_type": session.token_type,
        "expires_in": session.expires_in
    }


@router.post("/password-reset")
async def password_reset(
    data: PasswordResetRequest
) -> dict[str, str]:
    try:
        await request_password_reset(data.email)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to process password reset request."
        )

    return {
        "message": "If the account exists, a password reset email will be sent."
    }