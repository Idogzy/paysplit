
"""FastAPI dependencies for resolving authenticated application users."""

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.dependencies import get_db
from core.security import get_current_user
from models import User


async def get_current_user_profile(
    auth_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
) -> User:
    """Load the application profile for the authenticated Supabase user.

    Args:
        auth_user: Identity details returned by the authentication dependency.
        db: Database session used to load and synchronize the profile.

    Returns:
        The matching application user profile.

    Raises:
        HTTPException: If no profile exists or its verification status cannot
            be synchronized.
    """
    result = await db.execute(
        select(User).where(User.auth_provider_id == auth_user["id"])
    )

    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User profile not found"
        )

    verified = auth_user["email_verified"]

    if user.email_verified != verified:
        user.email_verified = verified

        try:
            await db.commit()
            await db.refresh(user)
        except Exception as error:
            await db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Could not synchronize email verification status"
            ) from error

    return user
