"""HTTP endpoints for managing user-owned bank beneficiaries."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.dependencies import get_db
from core.user_dependencies import get_current_user_profile
from models import User
from schemas.beneficiary import (
    BeneficiaryCreate,
    BeneficiaryResponse,
    BeneficiaryUpdate
)
from services.beneficiaries import (
    create_beneficiary,
    get_user_beneficiaries,
    get_beneficiary,
    update_beneficiary
)


router = APIRouter(
    prefix="/beneficiaries",
    tags=["Beneficiaries"]
)


@router.post(
    "",
    response_model=BeneficiaryResponse,
    status_code=status.HTTP_201_CREATED
)
async def add_beneficiary(
    data: BeneficiaryCreate,
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    """Create a beneficiary for the authenticated user.

    Args:
        data: Validated beneficiary and bank account details.
        current_user: Authenticated application profile.
        db: Database session used to persist the beneficiary.

    Returns:
        The created beneficiary response.
    """
    return await create_beneficiary(
        db,
        current_user.id,
        data.full_name,
        data.bank_name,
        data.bank_code,
        data.account_number
    )


@router.get("", response_model=list[BeneficiaryResponse])
async def list_beneficiaries(
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    """List beneficiaries owned by the authenticated user.

    Args:
        current_user: Authenticated application profile.
        db: Database session used for the query.

    Returns:
        The user's beneficiaries ordered by creation time.
    """
    return await get_user_beneficiaries(db, current_user.id)


@router.get(
    "/{beneficiary_id}",
    response_model=BeneficiaryResponse
)
async def retrieve_beneficiary(
    beneficiary_id: UUID,
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    """Retrieve one beneficiary belonging to the authenticated user.

    Args:
        beneficiary_id: Identifier of the beneficiary to retrieve.
        current_user: Authenticated application profile.
        db: Database session used for the query.

    Returns:
        The matching beneficiary response.

    Raises:
        HTTPException: If the beneficiary is absent or not user-owned.
    """
    beneficiary = await get_beneficiary(
        db,
        beneficiary_id,
        current_user.id
    )

    if beneficiary is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Beneficiary not found"
        )

    return beneficiary


@router.patch(
    "/{beneficiary_id}",
    response_model=BeneficiaryResponse
)
async def edit_beneficiary(
    beneficiary_id: UUID,
    data: BeneficiaryUpdate,
    current_user: User = Depends(get_current_user_profile),
    db: AsyncSession = Depends(get_db)
):
    """Change the activation state of a user's beneficiary.

    Args:
        beneficiary_id: Identifier of the beneficiary to update.
        data: Validated update fields.
        current_user: Authenticated application profile.
        db: Database session used for the update.

    Returns:
        The updated beneficiary response.

    Raises:
        HTTPException: If the beneficiary is absent or not user-owned.
    """
    beneficiary = await update_beneficiary(
        db,
        beneficiary_id,
        current_user.id,
        data.is_active
    )

    if beneficiary is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Beneficiary not found"
        )

    return beneficiary