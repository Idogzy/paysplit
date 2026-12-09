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