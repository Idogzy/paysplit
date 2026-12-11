"""HTTP endpoints for requesting and retrieving salary accounts."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.dependencies import get_db
from core.user_dependencies import get_current_user_profile
from models import User
from schemas.salary_account import (
    SalaryAccountCreate,
    SalaryAccountResponse
)
from services.monnify import MonnifyError
from services.salary_accounts import (
    create_salary_account,
    get_salary_account
)


router = APIRouter(
    prefix="/salary-accounts",
    tags=["Salary Accounts"]
)


@router.post(
    "",
    response_model=SalaryAccountResponse,
    status_code=status.HTTP_201_CREATED
)
async def create_salary_account_endpoint(
    data: SalaryAccountCreate,
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    """Create or return a reserved salary account for the current user.

    Args:
        data: Validated BVN used for the provider account request.
        current_user: Authenticated application profile.
        db: Database session used to persist the account.

    Returns:
        The salary account response.

    Raises:
        HTTPException: If email or identity verification is incomplete, or the
            provider cannot create the account.
    """
    if not current_user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Verify your email first"
        )

    try:
        return await create_salary_account(
            db,
            current_user,
            data.bvn.get_secret_value()
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(error)
        ) from error

    except MonnifyError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error)
        ) from error


@router.get(
    "",
    response_model=SalaryAccountResponse
)
async def retrieve_salary_account(
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    """Return the authenticated user's reserved salary account.

    Args:
        current_user: Authenticated application profile.
        db: Database session used for the query.

    Returns:
        The user's salary account response.

    Raises:
        HTTPException: If the user has no salary account.
    """
    account = await get_salary_account(db, current_user.id)

    if account is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Salary account not found"
        )

    return account