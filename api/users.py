"""HTTP endpoint for the authenticated user's profile."""

from fastapi import APIRouter, Depends

from core.user_dependencies import get_current_user_profile
from models import User
from schemas.user import UserResponse

router = APIRouter(prefix="/users", tags=["Users"])

@router.get("/me", response_model=UserResponse)
async def get_my_profile(
    current_user: User = Depends(get_current_user_profile)
):
    """Return the authenticated user's public profile.

    Args:
        current_user: Authenticated application profile.

    Returns:
        The profile serialized with ``UserResponse``.
    """
    return current_user